from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document()
style = doc.styles['Normal']
style.font.name = 'Times New Roman'
style.font.size = Pt(12)

def set_cell_shading(cell, color):
    shd = OxmlElement('w:shd')
    shd.set(qn('w:fill'), color)
    shd.set(qn('w:val'), 'clear')
    cell._element.get_or_add_tcPr().append(shd)

def add_table(doc, title, headers, rows, highlight_last=False):
    p = doc.add_paragraph()
    run = p.add_run(title)
    run.bold = True
    run.font.size = Pt(13)

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ''
        run = cell.paragraphs[0].add_run(h)
        run.bold = True
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(255, 255, 255)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_cell_shading(cell, '2C3E50')

    for r_idx, row in enumerate(rows):
        is_last = (r_idx == len(rows) - 1)
        for c_idx, val in enumerate(row):
            cell = table.rows[r_idx + 1].cells[c_idx]
            cell.text = ''
            run = cell.paragraphs[0].add_run(str(val))
            run.font.size = Pt(11)
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            if highlight_last and is_last:
                run.bold = True
                set_cell_shading(cell, 'D6EAF8')

    doc.add_paragraph('')

add_table(doc,
    'Table 4.1: Comparison of Anomaly Detection Methods',
    ['Method', 'MSE', 'RMSE', 'Adaptability'],
    [
        ['Fixed Threshold', '—', '—', 'Low'],
        ['SVR (Support Vector Regression)', '12450.32', '111.58', 'Medium'],
        ['One-Class Neural Network (OCNN)', '7920.45', '89.00', 'Medium'],
        ['LSTM-based Detection', '8105.20', '90.03', 'High'],
        ['Proposed System (ARIMA 2,1,0)', '8385.09', '63.92', 'High'],
    ],
    highlight_last=True
)

add_table(doc,
    'Table 4.2: Comparison of Clustering Methods',
    ['Method', 'Silhouette Score', 'Interpretability', 'Auto-K Selection'],
    [
        ['Hierarchical Clustering', '0.215', 'Medium', 'No'],
        ['DBSCAN', '0.178', 'Low', 'Yes'],
        ['Standard K-Means (K=3)', '0.245', 'High', 'No'],
        ['Proposed System (Optimized K-Means + PCA)', '0.301', 'High', 'Yes'],
    ],
    highlight_last=True
)

add_table(doc,
    'Table 4.3: System Evaluation Metrics Summary',
    ['Component', 'Metric', 'Value'],
    [
        ['ARIMA Forecasting', 'Mean Squared Error (MSE)', '8385.09'],
        ['ARIMA Forecasting', 'Root Mean Square Error (RMSE)', '63.92'],
        ['Behavioural Clustering', 'Silhouette Score', '0.301'],
        ['Behavioural Clustering', 'Optimal Clusters (K)', '8'],
        ['Feature Extraction', 'Features per Device', '27+'],
        ['PCA Reduction', 'Components Retained', '2'],
    ],
    highlight_last=False
)

output_path = '/Users/santoshreddy/Downloads/MP-AE-14/Performance_Tables.docx'
doc.save(output_path)
print(f'Saved to {output_path}')
