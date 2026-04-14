import re

with open('index.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Replace view-sections with stacked sections
html = html.replace('id="view-dashboard" class="view-section active"', 'id="dashboard" class="dashboard-section" style="margin-bottom: 2rem;"')
html = html.replace('id="view-upload" class="view-section hidden"', 'id="upload" class="dashboard-section" style="margin-bottom: 2rem;"')
html = html.replace('id="view-anomalies" class="view-section hidden"', 'id="anomalies" class="dashboard-section" style="margin-bottom: 2rem;"')
html = html.replace('id="view-clustering" class="view-section hidden"', 'id="clustering" class="dashboard-section" style="margin-bottom: 2rem;"')
html = html.replace('id="view-analytics" class="view-section hidden"', 'id="analytics" class="dashboard-section" style="margin-bottom: 2rem;"')

bento_match = re.search(r'<div class="bento-grid">(.*?)<!-- Charts -->', html, re.DOTALL)
if bento_match:
    bento_content = bento_match.group(1)
    
    charts_content = re.search(r'<!-- Charts -->(.*?)</div>\s*</div>\s*<!-- Upload View -->', html, re.DOTALL)
    
    if charts_content:
        new_dashboard = f"""
                <div class="charts-grid">
                    <!-- Charts -->
                    {charts_content.group(1)}
                </div>
        """
        
        # Replace the entire view-dashboard inner content
        html = re.sub(r'<div class="bento-grid">.*?</div>\s*</div>\s*<!-- Upload View -->', new_dashboard + '</div>\n\n            <!-- Upload View -->', html, flags=re.DOTALL)
        
        # Now append the metrics at the bottom of main
        metrics_html = f"""
            <!-- Metrics View -->
            <div id="metrics" class="dashboard-section" style="margin-top: 3rem; padding-top: 2rem; border-top: 1px solid var(--border-subtle);">
                <h3 style="margin-bottom: 1.5rem; font-size: 1.25rem;"><i class="fa-solid fa-chart-pie"></i> System Metrics Preview</h3>
                <div class="stats-grid">
                    {bento_content.split('<!-- Performance Metrics Card -->')[0]}
                </div>
                <!-- Performance Metrics Card -->
                {bento_content.split('<!-- Performance Metrics Card -->')[1]}
            </div>
        """
        
        html = html.replace('<!-- Connect Meter Modal -->', metrics_html + '\n            <!-- Connect Meter Modal -->')

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(html)
print('HTML updated successfully')
