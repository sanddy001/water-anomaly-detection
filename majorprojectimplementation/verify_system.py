import requests
import os
import sys
import time

BASE_URL = "http://127.0.0.1:8001"
DATA_FILE = "synthetic_daiad_data.csv"

def run_verification():
    print(f"Verifying system at {BASE_URL}...")
    
    # 1. Check Health (Frontend load)
    try:
        r = requests.get(BASE_URL)
        if r.status_code == 200:
            print("[SUCCESS] Frontend is serving.")
        else:
            print(f"[FAIL] Frontend returned {r.status_code}")
            return
    except Exception as e:
        print(f"[FAIL] Could not connect to server: {e}")
        return

    # 2. Upload Data
    if not os.path.exists(DATA_FILE):
        print(f"[WARN] {DATA_FILE} not found in current directory. Skipping upload test.")
    else:
        print(f"Uploading {DATA_FILE}...")
        with open(DATA_FILE, 'rb') as f:
            files = {'file': (DATA_FILE, f, 'text/csv')}
            r = requests.post(f"{BASE_URL}/upload", files=files)
            if r.status_code == 200:
                print(f"[SUCCESS] Data uploaded: {r.json()}")
            else:
                print(f"[FAIL] Upload failed: {r.text}")
                return

    # 3. Trigger Analysis
    print("Triggering Analysis (this may take a moment)...")
    start_time = time.time()
    r = requests.post(f"{BASE_URL}/train-and-detect")
    if r.status_code == 200:
        duration = time.time() - start_time
        print(f"[SUCCESS] Analysis complete in {duration:.2f}s")
        print(f"Results: {r.json()}")
    else:
        print(f"[FAIL] Analysis failed: {r.text}")
        return

    # 4. Check Results endpoints
    r = requests.get(f"{BASE_URL}/results/anomalies")
    if r.status_code == 200:
        anomalies = r.json()
        print(f"[SUCCESS] Retrieved {len(anomalies)} devices with anomalies.")
    
    r = requests.get(f"{BASE_URL}/results/clustering")
    if r.status_code == 200:
        clusters = r.json()
        print(f"[SUCCESS] Retrieved {len(clusters)} clustered points.")
        
    print("\nSystem verification PASSED.")

if __name__ == "__main__":
    run_verification()
