import pandas as pd
import numpy as np
from datetime import datetime, timedelta

def generate_synthetic_data(num_users=50, days=365):
    """
    Generates synthetic water consumption data mimicking the DAIAD dataset.
    Includes normal patterns, anomalies (leaks), and data quality issues (non-monotonicity).
    """
    data = []
    
    start_date = datetime(2022, 1, 1)
    
    for user_id in range(num_users):
        print(f"Generating data for User {user_id}...")
        current_time = start_date
        cumulative_volume = np.random.uniform(100, 1000) # Start with some reading
        
        # User behavior profile
        base_consumption = np.random.uniform(5, 15) # liters per hour average
        is_leaky_user = np.random.random() < 0.1 # 10% chance of having a major leak
        
        for day in range(days):
            # Daily pattern (diurnal)
            for hour in range(24):
                # Basic diurnal curve
                if 2 <= hour <= 5:
                    hourly_flow = np.random.uniform(0, 1) # Night
                elif 6 <= hour <= 9:
                    hourly_flow = np.random.normal(base_consumption * 2, 5) # Morning peak
                elif 17 <= hour <= 21:
                    hourly_flow = np.random.normal(base_consumption * 1.5, 3) # Evening peak
                else:
                    hourly_flow = np.random.normal(base_consumption, 2)
                
                hourly_flow = max(0, hourly_flow)
                
                # Introduce Anomalies
                
                # 1. Leak (Continuous flow)
                if is_leaky_user and day > 50: # Leak starts after day 50
                    hourly_flow += np.random.uniform(10, 20)
                
                # 2. Burst (Spike)
                if np.random.random() < 0.001: # Rare burst
                    hourly_flow += np.random.uniform(50, 100)
                
                # Update volume
                previous_volume = cumulative_volume
                cumulative_volume += hourly_flow
                
                # Introduce Data Quality Issues
                
                # 1. Non-Monotonic (Counter Reset or Error)
                if np.random.random() < 0.0005: # Rare counter glitch
                    cumulative_volume = previous_volume - np.random.uniform(10, 50)
                
                # 2. Missing Data (Skip recording)
                if np.random.random() < 0.01:
                    current_time += timedelta(hours=1)
                    continue
                
                data.append({
                    'meter_id': f'METER_{user_id:04d}',
                    'timestamp': current_time,
                    'volume_total': cumulative_volume, # DAIAD often uses cumulative
                    'flow_rate': hourly_flow
                })
                
                current_time += timedelta(hours=1)
                
    df = pd.DataFrame(data)
    return df

if __name__ == "__main__":
    print("Starting Synthetic Data Generation...")
    df = generate_synthetic_data(num_users=10, days=60) # Smaller set for testing
    output_path = "synthetic_daiad_data.csv"
    df.to_csv(output_path, index=False)
    print(f"Data generated and saved to {output_path}. Shape: {df.shape}")
