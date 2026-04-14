# Water Consumption Anomaly Detection System

## Project Overview
An intelligent system for detecting anomalies in water consumption patterns using machine learning algorithms.

## Key Features
- **ARIMA-based Anomaly Detection**: Time-series analysis to identify unusual consumption patterns
- **K-Means Clustering with PCA**: Groups users/devices by behavioral patterns
- **Interactive Dashboard**: Modern web interface with real-time visualizations
- **Device-Level Analytics**: Filter and analyze individual device metrics

## Technology Stack
| Component | Technology |
|-----------|------------|
| Backend | Python, FastAPI |
| ML Models | ARIMA (statsmodels), K-Means (scikit-learn) |
| Frontend | HTML5, CSS3, JavaScript |
| Visualization | Chart.js |

## Mathematical Models

### ARIMA (AutoRegressive Integrated Moving Average)
- Model: ARIMA(2,1,0)
- Detects anomalies based on residual analysis (values exceeding 3 standard deviations)

### K-Means Clustering
- Features: Mean, std, max, min consumption + temporal patterns
- PCA for dimensionality reduction and visualization

## How to Run

1. **Install Dependencies**
   ```
   pip install -r backend\requirements.txt
   ```

2. **Start the Application**
   ```
   run_project.bat
   ```

3. **Access Dashboard**
   - Open http://127.0.0.1:8001 in your browser

## Demo Steps for Faculty

1. **Upload Dataset**: Go to "Data Upload" tab and upload the CSV file
2. **Run Analysis**: Click "Run Analysis" button
3. **View Results**:
   - **Dashboard**: Overview stats and consumption chart
   - **Anomalies**: List of detected anomalies per device
   - **Clustering**: PCA visualization of user behavior groups
   - **Analytics**: Daily trends and hourly usage patterns
4. **Filter by Device**: Use the dropdown to see device-specific metrics

## Dataset Format
Required columns: `userId`, `deviceId`, `time`, `consume`, `totalConsume`

## Project Structure
```
water-anomaly-detection/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI application
│   │   └── core/
│   │       ├── preprocessing.py  # Data preprocessing
│   │       └── models/
│   │           ├── anomaly_arima.py  # ARIMA model
│   │           └── clustering.py      # K-Means clustering
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── css/style.css
│   └── js/app.js
└── run_project.bat
```

## Author
Major Project - Water Anomaly Detection System
