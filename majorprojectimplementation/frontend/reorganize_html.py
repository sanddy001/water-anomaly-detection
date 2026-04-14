import os

html_content = '''<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Anomaly Detection of Water Consumption</title>
    <!-- Fonts -->
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <!-- Icons -->
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <!-- Chart.js -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <!-- Custom CSS -->
    <link rel="stylesheet" href="/static/css/style.css?v=3">
</head>

<body>
    <div class="app-container">
        <!-- Sidebar -->
        <aside class="sidebar">
            <div class="logo gen-z-vibe">
                <div style="position: relative;">
                    <i class="fa-solid fa-droplet anomaly-icon" style="font-size: 2.5rem;"></i>
                    <i class="fa-solid fa-exclamation"
                        style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); font-size: 1.2rem; color: #0f172a;"></i>
                </div>
                <div style="display: flex; flex-direction: column; gap: 0;">
                    <span class="catchy-title" style="font-size: 1.1rem; color: #fff;">ANOMALY DETECTION</span>
                    <span class="catchy-title"
                        style="font-size: 0.8rem; color: var(--text-secondary); letter-spacing: 2px;">IN WATER
                        CONSUMPTION</span>
                </div>
            </div>
            <nav>
                <ul>
                    <li class="active" data-view="dashboard">
                        <i class="fa-solid fa-chart-line"></i> Dashboard
                    </li>
                    <li data-view="upload">
                        <i class="fa-solid fa-upload"></i> Data Upload
                    </li>
                    <li data-view="anomalies">
                        <i class="fa-solid fa-triangle-exclamation"></i> Anomalies
                    </li>
                    <li data-view="clustering">
                        <i class="fa-solid fa-network-wired"></i> Clustering
                    </li>
                    <li data-view="analytics">
                        <i class="fa-solid fa-chart-bar"></i> Analytics
                    </li>
                </ul>
            </nav>
            <div class="status-panel">
                <h4>System Status</h4>
                <div id="system-status" class="status-indicator ready">Ready</div>
            </div>
        </aside>

        <!-- Main Content -->
        <main class="main-content">
            <header>
                <div class="header-title">
                    <h2 id="page-title">Dashboard Overview</h2>
                    <p>Real-time anomaly detection and consumption analytics</p>
                </div>
                <div class="header-actions">
                    <select id="device-selector" class="device-select">
                        <option value="">All Devices</option>
                    </select>
                    <button id="connect-meter-btn" class="btn-primary"
                        style="background: linear-gradient(135deg, #10b981, #059669);">
                        <i class="fa-solid fa-link"></i> Connect Meter
                    </button>
                    <!-- Simulator Button Removed as per request (Hidden logic) -->
                    <button id="run-analysis-btn" class="btn-primary">
                        <i class="fa-solid fa-play"></i> Run Analysis
                    </button>
                </div>
            </header>

            <!-- 1. Upload View (Prioritized for data ingestion setup) -->
            <div id="upload" class="dashboard-section" style="margin-bottom: 3rem;">
                <h3 style="margin-bottom: 1rem; color: var(--text-secondary);"><i class="fa-solid fa-database"></i> 1. Data Ingestion</h3>
                <div class="upload-container" style="max-width: 100%; margin: 0;">
                    <div class="drop-zone" id="drop-zone">
                        <i class="fa-solid fa-cloud-arrow-up"></i>
                        <h3>Drag & Drop Dataset (CSV or Excel)</h3>
                        <p>or click to browse</p>
                    </div>
                    <input type="file" id="file-input" accept=".csv, .xlsx, .xls" hidden>
                    <div id="upload-status" class="upload-status"></div>
                </div>
            </div>

            <!-- 2. Dashboard View & Analytics View (Merged conceptually for Consumption Patterns) -->
            <div id="dashboard" class="dashboard-section" style="margin-bottom: 3rem;">
                <h3 style="margin-bottom: 1rem; color: var(--text-secondary);"><i class="fa-solid fa-chart-line"></i> 2. Consumption Patterns</h3>
                
                <div class="chart-card wide" style="margin-bottom: 1.5rem;">
                    <div class="chart-header">
                        <h3><i class="fa-solid fa-chart-area"></i> Consumption Overview</h3>
                    </div>
                    <div class="chart-container">
                        <canvas id="consumptionChart"></canvas>
                    </div>
                </div>

                <div id="analytics" class="charts-grid">
                    <div class="chart-card">
                        <div class="chart-header">
                            <h3><i class="fa-solid fa-calendar-days"></i> Daily Consumption Trend <span
                                    style="font-size: 0.8em; color: var(--text-secondary); font-weight: 400;">(Liters)</span>
                            </h3>
                        </div>
                        <div class="chart-container">
                            <canvas id="dailyTrendChart"></canvas>
                        </div>
                    </div>
                    <div class="chart-card">
                        <div class="chart-header">
                            <h3><i class="fa-solid fa-clock"></i> Hourly Usage Pattern <span
                                    style="font-size: 0.8em; color: var(--text-secondary); font-weight: 400;">(Liters)</span>
                            </h3>
                        </div>
                        <div class="chart-container">
                            <canvas id="hourlyPatternChart"></canvas>
                        </div>
                    </div>
                </div>
            </div>

            <!-- 3. Anomalies View -->
            <div id="anomalies" class="dashboard-section" style="margin-bottom: 3rem;">
                <h3 style="margin-bottom: 1rem; color: var(--text-secondary);"><i class="fa-solid fa-triangle-exclamation"></i> 3. Anomaly Detection Results</h3>
                
                <div class="charts-grid" style="margin-bottom: 1.5rem;">
                    <div class="chart-card">
                        <div class="chart-header">
                            <h3><i class="fa-solid fa-chart-bar"></i> Anomalies by Device</h3>
                        </div>
                        <div class="chart-container">
                            <canvas id="anomalyBarChart"></canvas>
                        </div>
                    </div>
                    <div class="chart-card">
                        <div class="chart-header" style="justify-content: space-between; display: flex; align-items: center;">
                            <h3><i class="fa-solid fa-timeline"></i> Anomaly Timeline</h3>
                            <button id="export-btn" class="btn-primary" style="padding: 0.4rem 0.8rem; font-size: 0.85rem;">
                                <i class="fa-solid fa-download"></i> Export CSV
                            </button>
                        </div>
                        <div class="chart-container">
                            <canvas id="anomalyTimelineChart"></canvas>
                        </div>
                    </div>
                </div>

                <div class="table-container">
                    <table id="anomalies-table">
                        <thead>
                            <tr>
                                <th>Device ID</th>
                                <th>Anomaly Count</th>
                                <th>Timestamp(s)</th>
                                <th>Status</th>
                            </tr>
                        </thead>
                        <tbody>
                            <!-- Populated by JS -->
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- 4. Clustering View -->
            <div id="clustering" class="dashboard-section" style="margin-bottom: 3rem;">
                <h3 style="margin-bottom: 1rem; color: var(--text-secondary);"><i class="fa-solid fa-network-wired"></i> 4. User Behavior Clustering</h3>
                <div class="chart-card wide">
                    <div class="chart-header">
                        <h3><i class="fa-solid fa-diagram-project"></i> Principal Component Analysis (PCA)</h3>
                    </div>
                    <div class="chart-container tall">
                        <canvas id="clusterChart"></canvas>
                    </div>
                </div>
            </div>
            
            <!-- 5. Metrics View (Bottom Preview) -->
            <div id="metrics" class="dashboard-section" style="margin-top: 2rem; padding-top: 2rem; border-top: 1px solid var(--border-subtle); padding-bottom: 3rem;">
                <h3 style="margin-bottom: 1.5rem; font-size: 1.25rem;"><i class="fa-solid fa-chart-pie"></i> System Metrics Preview</h3>
                <div class="stats-grid" style="margin-bottom: 1.5rem;">
                    <!-- Stat Cards -->
                    <div class="stat-card gradient-blue area-stat1">
                        <div class="icon-box blue"><i class="fa-solid fa-microchip"></i></div>
                        <div class="stat-info">
                            <h3>Monitored Devices</h3>
                            <p id="stat-devices">--</p>
                        </div>
                    </div>
                    <div class="stat-card gradient-red area-stat2">
                        <div class="icon-box red"><i class="fa-solid fa-circle-exclamation"></i></div>
                        <div class="stat-info">
                            <h3>Anomalies Detected</h3>
                            <p id="stat-anomalies">--</p>
                        </div>
                    </div>
                    <div class="stat-card gradient-purple area-stat3">
                        <div class="icon-box purple"><i class="fa-solid fa-layer-group"></i></div>
                        <div class="stat-info">
                            <h3>Behavioral Clusters</h3>
                            <p id="stat-clusters">--</p>
                        </div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-icon" style="background: rgba(34, 197, 94, 0.1); color: var(--success);">
                            <i class="fa-solid fa-droplet"></i>
                        </div>
                        <div class="stat-info">
                            <h3>Total Analyzed (L)</h3>
                            <p id="stat-consumption">--</p>
                        </div>
                    </div>
                </div>
                
                <!-- Performance Metrics Card -->
                <div class="stat-card area-perf" style="display: flex; justify-content: space-around; padding: 2rem; background: var(--bg-card); border-radius: 1rem;">
                    <div class="perf-item" style="text-align: center;">
                        <h4 style="color: var(--text-secondary); font-size: 0.9rem; margin-bottom: 0.5rem;">ARIMA Accuracy (MSE)</h4>
                        <p id="perf-mse" style="font-size: 1.5rem; font-weight: 700; color: var(--cyan);">--</p>
                    </div>
                    <div class="perf-divider" style="width: 1px; height: 40px; background: var(--border-subtle);"></div>
                    <div class="perf-item" style="text-align: center;">
                        <h4 style="color: var(--text-secondary); font-size: 0.9rem; margin-bottom: 0.5rem;">Error Margin (RMSE)</h4>
                        <p id="perf-rmse" style="font-size: 1.5rem; font-weight: 700; color: var(--text-primary);">--</p>
                    </div>
                    <div class="perf-divider" style="width: 1px; height: 40px; background: var(--border-subtle);"></div>
                    <div class="perf-item" style="text-align: center;">
                        <h4 style="color: var(--text-secondary); font-size: 0.9rem; margin-bottom: 0.5rem;">Cluster Separation (Silhouette)</h4>
                        <p id="perf-silhouette" style="font-size: 1.5rem; font-weight: 700; color: var(--purple);">--</p>
                    </div>
                </div>
            </div>
        
            <!-- Connect Meter Modal -->
            <div id="connect-modal" class="modal hidden">
                <div class="modal-content">
                    <span id="close-modal" class="close"
                        onclick="document.getElementById('connect-modal').classList.add('hidden')">&times;</span>
                    <h2><i class="fa-solid fa-link"></i> Connect Smart Meter</h2>
                    <p>Enter your device details to start streaming.</p>

                    <div class="form-group">
                        <label>Device ID</label>
                        <input type="text" id="modal-device-id" placeholder="e.g. METER_HQ_01" value="METER_HQ_01">
                    </div>

                    <div class="form-group">
                        <label>API Key</label>
                        <input type="text" id="modal-api-key" placeholder="Paste Key Here" value="DEMO_KEY_123">
                    </div>

                    <div style="display: flex; gap: 1rem; margin-top: 1rem;">
                        <button id="modal-cancel-btn" class="btn-secondary" style="flex: 1;"
                            onclick="document.getElementById('connect-modal').classList.add('hidden')">Cancel</button>
                        <button id="modal-connect-btn" class="btn-primary" style="flex: 1;">Connect & Start</button>
                    </div>
                    <div id="modal-status" class="modal-status"></div>
                </div>
            </div>

        </main>
    </div>

    <script src="/static/js/app.js?v=3"></script>
</body>

</html>
'''

with open('e:/SEM/MAJOR PROJ/majorprojectimplementation/majorprojectimplementation/frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(html_content)
print("Updated index.html to have a very clean, structured layout.")
