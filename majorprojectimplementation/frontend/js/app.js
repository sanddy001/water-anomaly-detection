const API_URL = 'http://127.0.0.1:8001';

// State
let charts = {};
let selectedDevice = '';

// Elements (initialized later)
let runBtn, statusDiv, fileInput, dropZone, deviceSelector, connectMeterBtn, connectModal, modalCloseBtn, modalConnectBtn, modalDeviceIdInput, modalApiKeyInput, modalStatusDiv, exportBtn;

console.log("Script loaded");

function initElements() {
    runBtn = document.getElementById('run-analysis-btn');
    exportBtn = document.getElementById('export-btn');
    statusDiv = document.getElementById('system-status');
    fileInput = document.getElementById('file-input');
    dropZone = document.getElementById('drop-zone');
    deviceSelector = document.getElementById('device-selector');
    connectMeterBtn = document.getElementById('connect-meter-btn');

    // Modal Elements
    connectModal = document.getElementById('connect-modal');
    modalCloseBtn = document.getElementById('close-modal');
    modalConnectBtn = document.getElementById('modal-connect-btn');
    modalDeviceIdInput = document.getElementById('modal-device-id');
    modalApiKeyInput = document.getElementById('modal-api-key');
    modalStatusDiv = document.getElementById('modal-status');

    if (!connectMeterBtn) console.error("Critical: Connect Btn not found");

    setupListeners();
}

function setupListeners() {
    // Navigation
    document.querySelectorAll('.sidebar li').forEach(item => {
        item.addEventListener('click', () => {
            // ... existing nav logic ...
            document.querySelectorAll('.sidebar li').forEach(li => li.classList.remove('active'));
            item.classList.add('active');

            const viewId = item.getAttribute('data-view');
            const targetEl = document.getElementById(viewId);
            if (targetEl) {
                targetEl.scrollIntoView({ behavior: 'smooth' });
            }
        });
    });

    // Device Selector
    deviceSelector.addEventListener('change', async (e) => {
        selectedDevice = e.target.value;
        await loadVisualizations();
        await loadStats();
    });

    // Upload
    if (dropZone) {
        dropZone.addEventListener('click', () => fileInput.click());
        dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.style.borderColor = '#3b82f6'; });
        dropZone.addEventListener('dragleave', (e) => { e.preventDefault(); dropZone.style.borderColor = 'rgba(255,255,255,0.08)'; });
        dropZone.addEventListener('drop', (e) => {
            e.preventDefault();
            dropZone.style.borderColor = 'rgba(255,255,255,0.08)';
            handleFileUpload(e.dataTransfer.files[0]);
        });
        fileInput.addEventListener('change', (e) => handleFileUpload(e.target.files[0]));
    }

    // Analysis
    if (runBtn) {
        runBtn.addEventListener('click', async () => {
            setLoading(true);
            try {
                const res = await fetch(`${API_URL}/train-and-detect`, { method: 'POST' });
                const data = await res.json();

                if (res.ok) {
                    await loadVisualizations();
                    await loadStats();
                    alert("Analysis Complete!");
                } else {
                    alert("Error: " + data.detail);
                }
            } catch (err) {
                console.error(err);
                alert("System Error. Check console.");
            } finally {
                setLoading(false);
            }
        });
    }

    // Export (NEW)
    if (exportBtn) {
        exportBtn.addEventListener('click', () => {
            alert("Downloading Report...");
            window.open(`${API_URL}/results/export-anomalies`, '_blank');
        });
    }

    // Connect Handler
    if (connectMeterBtn) {
        connectMeterBtn.addEventListener('click', () => {
            connectModal.classList.remove('hidden');
        });
    }

    // Modal Handlers
    if (modalCloseBtn) {
        modalCloseBtn.addEventListener('click', () => {
            connectModal.classList.add('hidden');
            modalStatusDiv.innerText = '';
        });
    }

    window.addEventListener('click', (e) => {
        if (e.target === connectModal) {
            connectModal.classList.add('hidden');
            modalStatusDiv.innerText = '';
        }
    });

    if (modalConnectBtn) {
        modalConnectBtn.addEventListener('click', async () => {
            const deviceId = modalDeviceIdInput.value;
            const apiKey = modalApiKeyInput.value;

            if (!deviceId || !apiKey) {
                modalStatusDiv.innerHTML = '<span style="color:var(--danger)">Please fill all fields</span>';
                return;
            }

            modalStatusDiv.innerHTML = '<span style="color:var(--primary)">Verifying...</span>';

            try {
                // Verify
                const res = await fetch(`${API_URL}/verify-key?key=${apiKey}&deviceId=${deviceId}`, { method: 'POST' });

                if (!res.ok) {
                    modalStatusDiv.innerHTML = '<span style="color:var(--danger)">Invalid API Key</span>';
                    return;
                }

                const data = await res.json();
                modalStatusDiv.innerHTML = '<span style="color:var(--success)">Connected! <i class="fa-solid fa-check"></i></span>';

                // Hide modal after delay
                setTimeout(() => {
                    connectModal.classList.add('hidden');
                    modalStatusDiv.innerText = '';
                    alert(`✅ Connected!\n\n${data.message}`);
                }, 1000);

                // Start Polling
                if (!pollingInterval) startPolling();

                // Refresh
                setTimeout(loadDevices, 1000);

            } catch (err) {
                console.error(err);
                modalStatusDiv.innerHTML = '<span style="color:var(--danger)">Connection Failed</span>';
            }
        });
    }
}

function startPolling() {
    if (pollingInterval) clearInterval(pollingInterval);
    isStreaming = true;
    document.getElementById('system-status').innerText = "Live Streaming";
    document.getElementById('system-status').className = "status-indicator busy";

    // Refresh every 2 seconds (matching simulator push roughly, or faster to feel live)
    pollingInterval = setInterval(async () => {
        if (!selectedDevice) {
            // If no device selected, maybe just update stats
            await loadStats();
        } else {
            // If device selected, update charts
            const deviceParam = `?deviceId=${selectedDevice}&limit=50`; // Get latest 50 points
            const consumptionRes = await fetch(`${API_URL}/results/consumption${deviceParam}`);
            const consumptionData = await consumptionRes.json();

            // Update Consumption Chart Only (Efficiently)
            renderConsumptionChart(consumptionData);
            await loadStats();
        }
    }, 2000);
}

function setLoading(isLoading) {
    statusDiv.className = `status-indicator ${isLoading ? 'busy' : 'ready'}`;
    statusDiv.innerText = isLoading ? "Processing..." : "Ready";
    runBtn.disabled = isLoading;
}

// Load Stats
async function loadStats() {
    try {
        const res = await fetch(`${API_URL}/results/stats?deviceId=${selectedDevice}&_t=${Date.now()}`); // CACHE BUSTING
        const stats = await res.json();

        // Update stat card labels based on device selection
        const deviceLabel = selectedDevice ? `Device ${selectedDevice}` : 'Monitored Devices';
        const clusterLabel = selectedDevice ? 'Cluster' : 'Behavioral Clusters';

        document.getElementById('stat-devices').innerText = selectedDevice ? `#${selectedDevice}` : (stats.devices || 0);
        document.getElementById('stat-anomalies').innerText = stats.anomalies || 0;
        document.getElementById('stat-clusters').innerText = stats.clusters || 0;
        document.getElementById('stat-consumption').innerText = formatNumber(stats.total_consumption || 0);

        // Also load performance metrics
        await loadPerformanceMetrics();
    } catch (err) {
        console.error('Error loading stats:', err);
    }
}

function formatNumber(num) {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
    return num.toString();
}

async function loadVisualizations() {
    try {
        // 1. Consumption Chart
        const deviceParam = selectedDevice ? `?deviceId=${selectedDevice}&limit=200` : '?limit=200';
        const consumptionRes = await fetch(`${API_URL}/results/consumption${deviceParam}`);
        const consumptionData = await consumptionRes.json();

        // Fetch Forecast
        let forecastData = [];
        const displayedDeviceId = selectedDevice || (consumptionData.length > 0 ? consumptionData[0].deviceId : null);

        if (displayedDeviceId) {
            try {
                const forecastRes = await fetch(`${API_URL}/results/forecast?deviceId=${displayedDeviceId}`);
                if (forecastRes.ok) forecastData = await forecastRes.json();
            } catch (e) { console.error("Forecast fetch failed", e); }
        }

        renderConsumptionChart(consumptionData, forecastData);

        // 2. Anomalies Bar Chart
        const anomaliesRes = await fetch(`${API_URL}/results/anomalies`);
        const anomaliesData = await anomaliesRes.json();
        renderAnomaliesTable(anomaliesData);
        renderAnomalyBarChart(anomaliesData);
        renderAnomalyTimelineChart(anomaliesData);

        // 3. Clusters
        const clusterRes = await fetch(`${API_URL}/results/clustering`);
        const clusterData = await clusterRes.json();
        renderClusterChart(clusterData);

        // 4. Daily Trend
        const dailyParam = selectedDevice ? `?deviceId=${selectedDevice}` : '';
        const dailyRes = await fetch(`${API_URL}/results/daily-consumption${dailyParam}`);
        const dailyData = await dailyRes.json();
        renderDailyTrendChart(dailyData);

        // 5. Hourly Pattern
        const hourlyRes = await fetch(`${API_URL}/results/hourly-pattern${dailyParam}`);
        const hourlyData = await hourlyRes.json();
        renderHourlyPatternChart(hourlyData);

    } catch (err) {
        console.error('Error loading visualizations:', err);
    }
}

// Chart Colors
const chartColors = {
    blue: 'rgba(59, 130, 246, 1)',
    blueLight: 'rgba(59, 130, 246, 0.1)',
    red: 'rgba(239, 68, 68, 1)',
    redLight: 'rgba(239, 68, 68, 0.2)',
    green: 'rgba(34, 197, 94, 1)',
    purple: 'rgba(139, 92, 246, 1)',
    orange: 'rgba(249, 115, 22, 1)',
    cyan: 'rgba(6, 182, 212, 1)'
};

// Consumption Chart
// Consumption Chart
function renderConsumptionChart(data, forecastData = []) {
    const ctx = document.getElementById('consumptionChart').getContext('2d');

    if (data.length === 0) return;

    const deviceId = data[0]?.deviceId;
    const deviceData = data.filter(d => d.deviceId === deviceId);
    const labels = deviceData.map(d => new Date(d.time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
    const values = deviceData.map(d => d.consume);

    if (charts.consumption) charts.consumption.destroy();

    const gradient = ctx.createLinearGradient(0, 0, 0, 300);
    gradient.addColorStop(0, 'rgba(59, 130, 246, 0.4)');
    gradient.addColorStop(1, 'rgba(59, 130, 246, 0)');


    // Align Forecast to Chart Labels
    let forecastValues = [];
    if (forecastData.length > 0) {
        // Create map for O(1) lookup
        const forecastMap = new Map(forecastData.map(f => [new Date(f.time).getTime(), f.forecast]));

        forecastValues = deviceData.map(d => {
            const t = new Date(d.time).getTime();
            return forecastMap.get(t) || null; // Null breaks the line if missing
        });
    }

    charts.consumption = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: `Flow Rate (Device ${deviceId})`,
                    data: values,
                    borderColor: chartColors.blue,
                    backgroundColor: gradient,
                    fill: true,
                    tension: 0.4,
                    borderWidth: 2,
                    pointRadius: 0,
                    pointHoverRadius: 6,
                    pointHoverBackgroundColor: chartColors.blue,
                    order: 2
                },
                {
                    label: 'Expected (ARIMA)',
                    data: forecastValues,
                    borderColor: chartColors.orange,
                    backgroundColor: 'transparent',
                    borderDash: [5, 5],
                    borderWidth: 2,
                    pointRadius: 0,
                    pointHoverRadius: 0,
                    tension: 0.4,
                    order: 1
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { intersect: false, mode: 'index' },
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: 'rgba(15, 23, 42, 0.9)',
                    borderColor: chartColors.blue,
                    borderWidth: 1,
                    titleColor: '#fff',
                    bodyColor: '#94a3b8'
                }
            },
            scales: {
                y: {
                    grid: { color: 'rgba(255,255,255,0.05)', drawBorder: false },
                    ticks: { color: '#94a3b8' }
                },
                x: {
                    grid: { display: false },
                    ticks: { color: '#94a3b8', maxTicksLimit: 8 }
                }
            }
        }
    });
}

// Anomaly Bar Chart
function renderAnomalyBarChart(data) {
    const ctx = document.getElementById('anomalyBarChart').getContext('2d');

    if (data.length === 0) return;

    const labels = data.map(d => `Device ${d.deviceId}`);
    const values = data.map(d => d.anomaly_count);

    if (charts.anomalyBar) charts.anomalyBar.destroy();

    charts.anomalyBar = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Anomalies',
                data: values,
                backgroundColor: values.map(v => v > 50 ? chartColors.red : v > 20 ? chartColors.orange : chartColors.green),
                borderRadius: 6,
                barThickness: 30
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                y: {
                    grid: { color: 'rgba(255,255,255,0.05)', drawBorder: false },
                    ticks: { color: '#94a3b8' }
                },
                x: {
                    grid: { display: false },
                    ticks: {
                        color: '#94a3b8',
                        autoSkip: false,
                        maxRotation: 45,
                        minRotation: 45,
                        callback: function (value, index, values) {
                            // Truncate long labels
                            const label = this.getLabelForValue(value);
                            return label.length > 15 ? label.substr(0, 12) + '...' : label;
                        }
                    }
                }
            }
        }
    });
}

// Anomaly Timeline Chart
function renderAnomalyTimelineChart(data) {
    const ctx = document.getElementById('anomalyTimelineChart');
    if (!ctx) return;

    if (data.length === 0) return;

    const labels = data.map(d => `Device ${d.deviceId}`);
    const values = data.map(d => d.anomaly_count);

    if (charts.anomalyTimeline) charts.anomalyTimeline.destroy();

    const gradient = ctx.getContext('2d').createLinearGradient(0, 0, ctx.width, 0);
    gradient.addColorStop(0, chartColors.red);
    gradient.addColorStop(1, chartColors.orange);

    charts.anomalyTimeline = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Anomaly Count',
                data: values,
                backgroundColor: gradient,
                borderRadius: 4
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#94a3b8' }
                },
                y: {
                    grid: { display: false },
                    ticks: { color: '#94a3b8' }
                }
            }
        }
    });
}

// Cluster Chart
function renderClusterChart(data) {
    const ctx = document.getElementById('clusterChart').getContext('2d');

    if (data.length === 0) return;

    const clusters = {};
    data.forEach(p => {
        if (!clusters[p.cluster]) clusters[p.cluster] = [];
        clusters[p.cluster].push({ x: p.pca_x, y: p.pca_y, deviceId: p.deviceId });
    });

    const clusterColors = [chartColors.blue, chartColors.red, chartColors.green, chartColors.purple, chartColors.orange];
    const datasets = Object.keys(clusters).map((c, i) => ({
        label: `Cluster ${c}`,
        data: clusters[c],
        backgroundColor: clusterColors[i % clusterColors.length],
        pointRadius: 8,
        pointHoverRadius: 12
    }));

    if (charts.cluster) charts.cluster.destroy();

    charts.cluster = new Chart(ctx, {
        type: 'scatter',
        data: { datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: '#94a3b8', usePointStyle: true, padding: 20 }
                },
                tooltip: {
                    callbacks: {
                        label: (ctx) => `Device: ${ctx.raw.deviceId}`
                    }
                }
            },
            scales: {
                y: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#94a3b8' },
                    title: { display: true, text: 'PCA Component 2', color: '#94a3b8' }
                },
                x: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#94a3b8' },
                    title: { display: true, text: 'PCA Component 1', color: '#94a3b8' }
                }
            }
        }
    });
}

// Daily Trend Chart
function renderDailyTrendChart(data) {
    const ctx = document.getElementById('dailyTrendChart');
    if (!ctx) return;

    if (data.length === 0) return;

    const labels = data.map(d => d.date);
    const values = data.map(d => d.total_consumption);

    if (charts.dailyTrend) charts.dailyTrend.destroy();

    const gradient = ctx.getContext('2d').createLinearGradient(0, 0, 0, 280);
    gradient.addColorStop(0, 'rgba(34, 197, 94, 0.3)');
    gradient.addColorStop(1, 'rgba(34, 197, 94, 0)');

    charts.dailyTrend = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Daily Consumption',
                data: values,
                borderColor: chartColors.green,
                backgroundColor: gradient,
                fill: true,
                tension: 0.4,
                borderWidth: 2,
                pointRadius: 3,
                pointBackgroundColor: chartColors.green
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                y: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#94a3b8' }
                },
                x: {
                    grid: { display: false },
                    ticks: { color: '#94a3b8', maxTicksLimit: 10 }
                }
            }
        }
    });
}

// Hourly Pattern Chart (Heatmap-style bar)
function renderHourlyPatternChart(data) {
    const ctx = document.getElementById('hourlyPatternChart');
    if (!ctx) return;

    if (data.length === 0) return;

    // Aggregate by hour
    const hourlyData = {};
    data.forEach(d => {
        const hour = d.hour_of_day;
        if (!hourlyData[hour]) hourlyData[hour] = [];
        hourlyData[hour].push(d.consume);
    });

    const labels = Array.from({ length: 24 }, (_, i) => `${i}:00`);
    const values = labels.map((_, i) => {
        const hourVals = hourlyData[i] || [0];
        return hourVals.reduce((a, b) => a + b, 0) / hourVals.length;
    });

    const maxVal = Math.max(...values);
    const colors = values.map(v => {
        const intensity = v / maxVal;
        if (intensity > 0.7) return chartColors.red;
        if (intensity > 0.4) return chartColors.orange;
        return chartColors.cyan;
    });

    if (charts.hourlyPattern) charts.hourlyPattern.destroy();

    charts.hourlyPattern = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Avg Consumption',
                data: values,
                backgroundColor: colors,
                borderRadius: 4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                y: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#94a3b8' }
                },
                x: {
                    grid: { display: false },
                    ticks: { color: '#94a3b8' }
                }
            }
        }
    });
}

// Anomalies Table
function renderAnomaliesTable(data) {
    const tbody = document.querySelector('#anomalies-table tbody');
    if (!tbody) return;

    tbody.innerHTML = '';
    data.forEach(item => {
        const tr = document.createElement('tr');
        const severity = item.anomaly_count > 50 ? 'Critical' : item.anomaly_count > 20 ? 'Warning' : 'Low';
        const severityClass = item.anomaly_count > 50 ? 'error' : item.anomaly_count > 20 ? 'warning' : 'success';
        tr.innerHTML = `
            <td>Device ${item.deviceId}</td>
            <td style="color: ${item.anomaly_count > 50 ? '#ef4444' : item.anomaly_count > 20 ? '#f59e0b' : '#22c55e'}; font-weight: 600;">${item.anomaly_count}</td>
            <td style="color: #94a3b8; font-size: 0.85rem;">${item.timestamps[0] || 'N/A'}...</td>
            <td><span class="status-indicator ${severityClass}">${severity}</span></td>
        `;
        tbody.appendChild(tr);
    });
}

// Initial load
// Initial load
document.addEventListener('DOMContentLoaded', () => {
    console.log("App Initialized");
    initElements();
    loadDevices();
});

// File Upload Handler
async function handleFileUpload(file) {
    if (!file) return;

    setLoading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
        const res = await fetch(`${API_URL}/upload`, {
            method: 'POST',
            body: formData
        });

        const data = await res.json();

        if (res.ok) {
            alert(`✅ Upload Successful!\n\n${data.filename || file.name} processed.`);
            loadDevices(); // Refresh list
        } else {
            alert(`❌ Upload Failed: ${res.status}\n\n${data.detail}`);
        }
    } catch (err) {
        console.error(err);
        alert("Upload Error: Check console for details.");
    } finally {
        setLoading(false);
    }
}

let isUploading = false; // Debounce flag

// Override previous implementation
async function handleFileUpload(file) {
    if (!file || isUploading) return; // Prevent double trigger

    isUploading = true;
    setLoading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
        const res = await fetch(`${API_URL}/upload`, {
            method: 'POST',
            body: formData
        });

        const data = await res.json();

        if (res.ok) {
            alert(`✅ Upload Successful!\n\n${data.filename || file.name} processed.`);
            loadDevices();
        } else {
            alert(`❌ Upload Failed: ${res.status}\n\n${data.detail}`);
        }
    } catch (err) {
        console.error(err);
        alert("Upload Error: Check console.");
    } finally {
        setLoading(false);
        isUploading = false; // Reset flag
        // Clear input so same file can be uploaded again if needed
        if (fileInput) fileInput.value = '';
    }
}

// Missing loadDevices implementation
async function loadDevices() {
    try {
        const res = await fetch(`${API_URL}/devices`);
        const devices = await res.json();

        // Clear existing options
        deviceSelector.innerHTML = '<option value="">All Devices</option>';

        devices.forEach(deviceId => {
            const option = document.createElement('option');
            option.value = deviceId;
            option.textContent = deviceId;
            deviceSelector.appendChild(option);
        });

        // Restore selection if still valid
        if (selectedDevice && devices.includes(selectedDevice)) {
            deviceSelector.value = selectedDevice;
        } else {
            selectedDevice = '';
        }
    } catch (err) {
        console.error("Failed to load devices:", err);
    }
}

// Load Performance Metrics
async function loadPerformanceMetrics() {
    try {
        const res = await fetch(`${API_URL}/results/performance`);
        const metrics = await res.json();

        const mseEl = document.getElementById('perf-mse');
        const rmseEl = document.getElementById('perf-rmse');
        const silEl = document.getElementById('perf-silhouette');

        if (mseEl) mseEl.innerText = metrics.mse ? metrics.mse.toFixed(4) : '--';
        if (rmseEl) rmseEl.innerText = metrics.rmse ? metrics.rmse.toFixed(4) : '--';
        if (silEl) silEl.innerText = metrics.silhouette_score ? metrics.silhouette_score.toFixed(3) : '--';

    } catch (err) {
        console.error("Failed to load metrics:", err);
    }
}

// Fixing 0.0 display issue for metrics
async function loadPerformanceMetrics() {
    try {
        const res = await fetch(`${API_URL}/results/performance?_t=${Date.now()}`); // CACHE BUSTING
        const metrics = await res.json();

        const mseEl = document.getElementById('perf-mse');
        const rmseEl = document.getElementById('perf-rmse');
        const silEl = document.getElementById('perf-silhouette');

        // Check for null/undefined specifically, allowing 0
        if (mseEl) mseEl.innerText = (metrics.mse !== null && metrics.mse !== undefined) ? metrics.mse.toFixed(4) : '--';
        if (rmseEl) rmseEl.innerText = (metrics.rmse !== null && metrics.rmse !== undefined) ? metrics.rmse.toFixed(4) : '--';
        if (silEl) silEl.innerText = (metrics.silhouette_score !== null && metrics.silhouette_score !== undefined) ? metrics.silhouette_score.toFixed(3) : '--';

    } catch (err) {
        console.error("Failed to load metrics:", err);
    }
}

// Clearing UI and Adding Cache Busting
async function handleFileUpload(file) {
    if (!file || isUploading) return;

    isUploading = true;
    setLoading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
        const res = await fetch(`${API_URL}/upload`, {
            method: 'POST',
            body: formData
        });

        const data = await res.json();

        if (res.ok) {
            alert(`✅ Upload Successful!\n\n${data.filename || file.name} received. Starting Analysis...`);

            // CLEAR OLD STATS
            document.getElementById('stat-devices').innerText = '--';
            document.getElementById('stat-anomalies').innerText = '--';
            document.getElementById('stat-consumption').innerText = '--';

            // AUTO-TRIGGER ANALYSIS
            if (runBtn) runBtn.click(); // Reuse existing click handler which calls train-and-detect
            else loadDevices();
        } else {
            alert(`❌ Upload Failed: ${res.status}\n\n${data.detail}`);
        }
    } catch (err) {
        console.error(err);
        alert("Upload Error: Check console.");
    } finally {
        setLoading(false);
        isUploading = false;
        if (fileInput) fileInput.value = '';
    }
}
