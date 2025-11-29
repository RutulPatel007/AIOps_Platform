from flask import Flask, request, jsonify
import subprocess
import os

app = Flask(__name__)

@app.route('/execute', methods=)
def execute_playbook():
    data = request.json
    action = data.get('playbook') # 'rollback' or 'restart'

    playbook_path = f"/ansible/playbooks/{action}.yml"
    inventory_path = "/ansible/inventory"

    if not os.path.exists(playbook_path):
        return jsonify({"error": "Playbook not found"}), 404

    # Run Ansible
    # We use ansible_connection=docker to manage sibling containers
    cmd = [
        "ansible-playbook",
        "-i", inventory_path,
        playbook_path
    ]

    print(f"Executing: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)

    print(result.stdout)
    print(result.stderr)

    if result.returncode == 0:
        return jsonify({"status": "success", "logs": result.stdout}), 200
    else:
        return jsonify({"status": "failure", "logs": result.stderr}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)