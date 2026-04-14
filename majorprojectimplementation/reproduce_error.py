
import pandas as pd
import io

def test_duplicate_columns_concat():
    print("Testing concatenation with duplicate columns...")
    
    # Create valid dataframe
    df1 = pd.DataFrame({'time': [1, 2], 'value': [10, 20]})
    
    # Create dataframe causing duplicate columns after normalization
    # Simulating: Original has "Time" and "time" (maybe one is empty or redundant)
    csv_content = "Time,time,value\n1,1,100\n2,2,200"
    df2 = pd.read_csv(io.StringIO(csv_content))
    
    # Simulate normalization logic from main.py
    df2.columns = [str(c).strip().lower() for c in df2.columns]
    print(f"df2 columns: {df2.columns.tolist()}")
    
    try:
        # Attempt concat
        res = pd.concat([df1, df2], ignore_index=True)
        print("Concat success!")
        print(res)
    except Exception as e:
        print(f"Concat failed as expected: {e}")

if __name__ == "__main__":
    test_duplicate_columns_concat()
