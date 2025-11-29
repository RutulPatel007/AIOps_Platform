import os
import time
import requests
import pandas as pd
from datetime import datetime, timedelta
from elasticsearch import Elasticsearch
from sklearn.ensemble import IsolationForest

# Config
ES_HOST = os.getenv("ES_HOST", "http://elasticsearch:9200")
REMEDIATION_URL = os.getenv("REMEDIATION_URL", "http://ansible-controller:5000/execute")
METRICS_INDEX = "metrics-*"
EVENTS_INDEX = "events-deployments"

es = Elasticsearch(ES_HOST)

def check_deployment_correlation(anomaly_time):
    """
    RCA: Check if a deployment happened within 10 mins before the anomaly.
    """
    # Look back 10 minutes from anomaly
    start_window = (anomaly_time - timedelta(minutes=10)).isoformat()
    end_window = anomaly_time.isoformat()

    query = {
        "bool": {
            "filter": [
                {"range": {"@timestamp": {"gte": start_window, "lte": end_window}}},
                {"term": {"event.type.keyword": "deployment"}}
            ]
        }
    }

    res = es.search(index=EVENTS_INDEX, query=query)
    if res['hits']['total']['value'] > 0:
        deploy_doc = res['hits']['hits']['_source']
        return True, deploy_doc
    return False, None

def analyze_system_health():
    print("[AIOps] Scanning metrics...")

    # 1. Fetch CPU Metrics (Last 5 mins)
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(minutes=5)

    query = {
        "bool": {
            "filter": [
                {"range": {"@timestamp": {"gte": start_time.isoformat(), "lte": end_time.isoformat()}}},
                {"exists": {"field": "process.cpu.usage"}}
            ]
        }
    }

    # 2. Prepare Data
    try:
        resp = es.search(index=METRICS_INDEX, query=query, size=500, _source=["@timestamp", "process.cpu.usage"])
        data = [doc['_source'] for doc in resp['hits']['hits']]

        if len(data) < 20:
            print("[AIOps] Insufficient data for ML model.")
            return

        df = pd.DataFrame(data)
        df['process.cpu.usage'] = df['process.cpu.usage'].fillna(0)

        # 3. Detect Anomalies (Isolation Forest)
        model = IsolationForest(contamination=0.1, random_state=42)
        df['anomaly_score'] = model.fit_predict(df[['process.cpu.usage']])

        # Filter anomalies (-1 indicates anomaly)
        anomalies = df[df['anomaly_score'] == -1]

        if not anomalies.empty:
            print(f"[AIOps] CRITICAL: Detected {len(anomalies)} anomalies.")
            latest_anomaly_time = pd.to_datetime(anomalies.iloc[-1]['@timestamp'])

            # 4. Perform Root Cause Analysis
            is_deploy_related, deploy_info = check_deployment_correlation(latest_anomaly_time)

            if is_deploy_related:
                print(f" Root Cause Identified: Bad Deployment {deploy_info.get('version')}")
                trigger_remediation("rollback", deploy_info)
            else:
                print(" Root Cause Unknown. Attempting self-healing restart.")
                trigger_remediation("restart", {"reason": "unknown_spike"})

    except Exception as e:
        print(f"[Error] Analysis failed: {e}")

def trigger_remediation(action, context):
    payload = {
        "playbook": action,
        "extra_vars": context
    }
    try:
        requests.post(REMEDIATION_URL, json=payload)
        print(f"[AIOps] Remediation triggered: {action}")
    except Exception as e:
        print(f"[Error] Failed to contact Ansible Controller: {e}")

if __name__ == "__main__":
    print("Waiting for stack to initialize...")
    time.sleep(30)
    while True:
        analyze_system_health()
        time.sleep(60)