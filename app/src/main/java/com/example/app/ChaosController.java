package com.example.aiops;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ChaosController {
    private static final Logger logger = LoggerFactory.getLogger(ChaosController.class);

    @GetMapping("/chaos/latency")
    public String triggerLatency() throws InterruptedException {
        logger.warn("Simulating CPU/Latency Spike...");
        long endTime = System.currentTimeMillis() + 15000; // 15 seconds high load
        while (System.currentTimeMillis() < endTime) {
            Math.sqrt(Math.random());
        }
        return "Spike Complete";
    }
}