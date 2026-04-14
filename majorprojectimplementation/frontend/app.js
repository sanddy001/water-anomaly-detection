const API_URL = "http://localhost:8001";

let anomalyChartInstance = null;
let clusterChartInstance = null;

document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('generateBtn').addEventListener('click', generateData);
    document.getElementById('analyzeBtn').addEventListener('click', runAnalysis);
    document.getElementById('meterSelect').addEventListener('change', loadMeterData);

    // Initial fetch to see if data exists
    fetchStats();
});

async function generateData() {
    const btn = document.getElementById('generateBtn');
    const originalText = btn.innerHTML;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generating...';
    btn.disabled = true;

    try {
        const res = await fetch(`${API_URL}/generate-data?users=50&days=100`, { method: 'POST' });
        const data = await res.json();
        alert(`Success: ${data.message}`);
        fetchStats();
    } catch (e) {
        console.error(e);
        alert('Error generating data');
    } finally {
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

async function runAnalysis() {
    const btn = document.getElementById('analyzeBtn');
    const originalText = btn.innerHTML;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Analyzing...';
    btn.disabled = true;

    try {
        const res = await fetch(`${API_URL}/analyze`, { method: 'POST' });
        const data = await res.json();
        console.log("Analysis results:", data);

        updateStats(data.summary);
        await loadClusteringResults();
        await loadAnomalyResults();

    } catch (e) {
        console.error(e);
        alert('Error running analysis');
    } finally {
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

async function fetchStats() {
    // Basic stats can come from analyze or a separate endpoint
    // For now, we wait for comparison
}

function updateStats(summary) {
    if (!summary) return;
    document.getElementById('totalMeters').innerText = summary.total_meters || '-';
    document.getElementById('totalReadings').innerText = summary.total_readings ? summary.total_readings.toLocaleString() : '-';
    // Anomalies count comes from anomaly results usually, but if summary has it
}

async function loadClusteringResults() {
    try {
        const res = await fetch(`${API_URL}/results/clustering`);
        const clusters = await res.json();
        renderClusterChart(clusters);
    } catch (e) {
        console.error(e);
    }
}

async function loadAnomalyResults() {
    try {
        const res = await fetch(`${API_URL}/results/anomalies`);
        const anomalies = await res.json();

        // Populate dropdown
        const select = document.getElementById('meterSelect');
        select.innerHTML = '<option>Select Meter</option>';

        // Sum total anomalies
        let totalAnomalies = 0;

        anomalies.forEach(a => {
            const opt = document.createElement('option');
            opt.value = a.meter_id;
            opt.innerText = `${a.meter_id} (${a.anomaly_count} anomalies)`;
            select.appendChild(opt);
            totalAnomalies += a.anomaly_count;
        });

        document.getElementById('totalAnomalies').innerText = totalAnomalies;

        // Automatically load first meter
        if (anomalies.length > 0) {
            select.value = anomalies[0].meter_id;
            loadMeterForChart(anomalies[0].meter_id, anomalies[0].anomalies_indices);
        }

    } catch (e) {
        console.error(e);
    }
}

async function loadMeterData() {
    const meterId = document.getElementById('meterSelect').value;
    if (!meterId || meterId === 'Select Meter') return;

    // We need to fetch anomaly indices again or store them globally. 
    // Ideally endpoints should be better structured.
    // For now, re-fetch anomaly list to find the meter (inefficient but works for demo)
    const res = await fetch(`${API_URL}/results/anomalies`);
    const anomalies = await res.json();
    const meterData = anomalies.find(m => m.meter_id === meterId);

    if (meterData) {
        loadMeterForChart(meterId, meterData.anomalies_indices);
    }
}

async function loadMeterForChart(meterId, anomalyIndices) {
    // We need the raw time series data for this meter
    // Currently /data returns head. We need a filter endpoint or download all.
    // Let's assume we can filter on client side from getting a larger chunk or add endpoint.
    // IMPORTANT: Adding a filter parameter to /data in backend would be best.
    // For now, let's just fetch /data?limit=10000 and filter JS side (mock).
    // Actually, backend needs a specific endpoint for meter data. I'll add it or abuse /data

    // NOTE: I am adding this logic hoping backend supports filtering, if not I will modify backend.
    const res = await fetch(`${API_URL}/data?limit=50000`);
    const allData = await res.json();
    const userReadings = allData.filter(d => d.meter_id === meterId);

    renderAnomalyChart(userReadings, anomalyIndices);
}


function renderClusterChart(clusters) {
    const ctx = document.getElementById('clusterChart').getContext('2d');

    // Group by cluster
    const grouped = {};
    clusters.forEach(c => {
        if (!grouped[c.cluster]) grouped[c.cluster] = [];
        grouped[c.cluster].push({ x: c.pca_x, y: c.pca_y });
    });

    const datasets = Object.keys(grouped).map((clusterId, idx) => ({
        label: `Cluster ${clusterId}`,
        data: grouped[clusterId],
        backgroundColor: `hsl(${idx * 120}, 70%, 50%)`,
        pointRadius: 5
    }));

    if (clusterChartInstance) clusterChartInstance.destroy();

    clusterChartInstance = new Chart(ctx, {
        type: 'scatter',
        data: { datasets },
        options: {
            plugins: {
                legend: { labels: { color: '#94a3b8' } }
            },
            scales: {
                x: { grid: { color: '#334155' }, ticks: { color: '#94a3b8' } },
                y: { grid: { color: '#334155' }, ticks: { color: '#94a3b8' } }
            }
        }
    });
}

function renderAnomalyChart(data, anomalyIndices) {
    const ctx = document.getElementById('anomalyChart').getContext('2d');

    const labels = data.map(d => new Date(d.timestamp).toLocaleDateString());
    const flowValues = data.map(d => d.flow_rate);

    // Create anomaly dataset (scatter points on top of line)
    const anomalyPoints = flowValues.map((val, idx) => {
        // Warning: anomalyIndices might be relative to the user's specific sub-series.
        // Assuming data is sorted and indices match 0-based index of this specific array
        return anomalyIndices.includes(idx) ? val : null;
    });

    if (anomalyChartInstance) anomalyChartInstance.destroy();

    anomalyChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Flow Rate (L/h)',
                    data: flowValues,
                    borderColor: '#38bdf8',
                    borderWidth: 2,
                    tension: 0.4,
                    pointRadius: 0
                },
                {
                    label: 'Detected Anomalies',
                    data: anomalyPoints,
                    borderColor: '#ef4444',
                    backgroundColor: '#ef4444',
                    pointRadius: 6,
                    pointStyle: 'circle',
                    showLine: false
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { labels: { color: '#94a3b8' } }
            },
            scales: {
                x: { grid: { color: '#334155' }, ticks: { color: '#94a3b8' } },
                y: { grid: { color: '#334155' }, ticks: { color: '#94a3b8' } }
            }
        }
    });
}
