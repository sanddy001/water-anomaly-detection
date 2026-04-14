
import sys
import os
import glob
import pandas as pd
from pathlib import Path
import io

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

from app.main import load_and_normalize_csv

def verify_datasets():
    datasets_dir = Path("backend/datasets")
    files = glob.glob(str(datasets_dir / "*.csv"))
    
    print(f"Found {len(files)} files in {datasets_dir}")
    
    # 1. Regression Test for Duplicate Columns
    print("\n--- Regression Test: Duplicate Columns ---")
    dummy_csv = io.StringIO("Time,time,value\n1,1,100")
    # We need to bypass the file reading part of load_and_normalize_csv or mock it.
    # Since load_and_normalize_csv takes a PATH, let's create a temp file.
    with open("temp_dup_test.csv", "w") as f:
        f.write("Time,time,value,deviceId,consume\n1,1,100,D1,10")
    
    try:
        df = load_and_normalize_csv("temp_dup_test.csv")
        if df is not None:
            print(f"Loaded columns: {df.columns.tolist()}")
            if len(df.columns) == len(set(df.columns)):
                print("[SUCCESS] Columns are unique.")
            else:
                 print("[FAILURE] Duplicate columns found!")
        else:
             print("[FAILURE] Failed to load temp file.")
    except Exception as e:
        print(f"[ERROR] Regression test failed: {e}")
    finally:
        if os.path.exists("temp_dup_test.csv"):
            os.remove("temp_dup_test.csv")

    # 2. Verify all files
    # for f in files:
    #     try:
    #         load_and_normalize_csv(f)
    #     except Exception as e:
    #          print(f"Error on {f}: {e}")

if __name__ == "__main__":
    verify_datasets()
