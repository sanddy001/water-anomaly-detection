
import sys
import os
import requests
import json
import time
import random
import datetime
from pathlib import Path

# Add backend directory to path to import data_generator logic if needed,
# or just reimplement simple logic here to avoid complex imports.
# We'll implement a simple standalone generator based on data_generator.py logic.

API_URL = "http://127.0.0.1:8001/stream"
DEVICE_ID = "METER_SIM_001"
USER_ID = "USER_SIM_001"

# Configuration
UPDATE_INTERVAL_SECONDS = 120 # 2 minutes as requested

def generate_reading(previous_total, hour):
    """
    Generates a realistic reading for the current hour.
    """
    base_consumption = 10.0 # liters/hour avg
    
    # Diurnal pattern
    if 2 <= hour <= 5:
        factor = 0.1 # Night
    elif 6 <= hour <= 9:
        factor = 2.0 # Morning peak
    elif 17 <= hour <= 21:
        factor = 1.5 # Evening peak
    else:
        factor = 1.0
        
    flow_rate = random.normalvariate(base_consumption * factor, 2.0)
    flow_rate = max(0, flow_rate)
    
    # Random anomaly
    if random.random() < 0.05:
        print(">> Simulator: Generating Anomaly (Leak)!")
        flow_rate += 20.0
        
    new_total = previous_total + flow_rate
    return flow_rate, new_total


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Virtual Smart Meter Simulator')
    parser.add_argument('--device-id', type=str, default=DEVICE_ID, help='Device ID to simulate')
    parser.add_argument('--interval', type=int, default=UPDATE_INTERVAL_SECONDS, help='Update interval in seconds')
    args = parser.parse_args()

    sim_device_id = args.device_id
    interval = args.interval

    print(f"Starting Virtual Smart Meter Simulator ({sim_device_id})...")
    print(f"Target API: {API_URL}")
    print(f"Update Interval: {interval} seconds")
    
    current_total = 1000.0 # Initial meter reading
    
    try:
        while True:
            now = datetime.datetime.now()
            
            flow, current_total = generate_reading(current_total, now.hour)
            
            payload = {
                "deviceId": sim_device_id,
                "userId": f"USER_{sim_device_id}", # Simple mapping
                "time": now.isoformat(),
                "consume": round(flow, 3),
                "totalConsume": round(current_total, 3)
            }
            
            try:
                print(f"[{now.strftime('%H:%M:%S')}] Sending data: {payload['consume']}L (Total: {payload['totalConsume']}L)")
                response = requests.post(API_URL, json=payload)
                if response.status_code == 200:
                    print(f"   -> Success: {response.json()}")
                else:
                    print(f"   -> Failed: {response.status_code} - {response.text}")
            except Exception as e:
                print(f"   -> Connection Error: {e}")
                
            time.sleep(interval)
            
    except KeyboardInterrupt:
        print("\nSimulator stopped.")

if __name__ == "__main__":
    main()
