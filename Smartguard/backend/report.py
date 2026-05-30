import os
import sqlite3
import time
from fpdf import FPDF

DB_PATH      = os.path.join(os.path.dirname(__file__), '..', 'data', 'incidents.db')
REPORTS_DIR  = os.path.join(os.path.dirname(__file__), '..', 'static', 'reports')

def generate_pdf_report():
    try:
        os.makedirs(REPORTS_DIR, exist_ok=True)

        if os.path.exists(DB_PATH):
            conn = sqlite3.connect(DB_PATH)
            rows = conn.execute(
                "SELECT time, type, severity, zone FROM incidents ORDER BY time DESC"
            ).fetchall()
            conn.close()
        else:
            rows = []

        pdf = FPDF()
        pdf.add_page()
        pdf.set_fill_color(30, 30, 60)
        pdf.rect(0, 0, 210, 28, style='F')
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 18)
        pdf.set_y(8)
        # Note: Replaced em-dash "—" with regular hyphen "-" to prevent FPDF Unicode errors with basic fonts
        pdf.cell(0, 12, "SmartGuard - Incident Report", align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=9)
        pdf.cell(0, 6, f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}", align="C", new_x="LMARGIN", new_y="NEXT")
        
        pdf.set_y(36)
        pdf.set_text_color(30, 30, 30)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, f"Total incidents: {len(rows)}", new_x="LMARGIN", new_y="NEXT")
        high = sum(1 for r in rows if r[2] == "High")
        pdf.cell(0, 8, f"High severity:   {high}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)
        
        pdf.set_fill_color(50, 90, 160)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(52, 9, "Time",          border=0, fill=True, new_x="RIGHT", new_y="TOP")
        pdf.cell(58, 9, "Incident Type", border=0, fill=True, new_x="RIGHT", new_y="TOP")
        pdf.cell(36, 9, "Severity",      border=0, fill=True, new_x="RIGHT", new_y="TOP")
        pdf.cell(36, 9, "Zone",          border=0, fill=True, new_x="LMARGIN", new_y="NEXT")
        
        pdf.set_font("Helvetica", size=9)
        for i, (ts, itype, sev, zone) in enumerate(rows):
            bg = (245, 245, 255) if i % 2 == 0 else (255, 255, 255)
            pdf.set_fill_color(*bg)
            if sev == "High":
                pdf.set_text_color(180, 30, 30)
            else:
                pdf.set_text_color(30, 30, 30)
            pdf.cell(52, 8, str(ts),    border=0, fill=True, new_x="RIGHT", new_y="TOP")
            pdf.cell(58, 8, str(itype), border=0, fill=True, new_x="RIGHT", new_y="TOP")
            pdf.cell(36, 8, str(sev),   border=0, fill=True, new_x="RIGHT", new_y="TOP")
            pdf.cell(36, 8, str(zone),  border=0, fill=True, new_x="LMARGIN", new_y="NEXT")
            
        pdf.set_y(-18)
        pdf.set_text_color(150, 150, 150)
        pdf.set_font("Helvetica", "I", 8)
        pdf.cell(0, 6, "SmartGuard - AI Industrial Safety System", align="C", new_x="LMARGIN", new_y="NEXT")
        
        filename = f"report_{time.strftime('%Y%m%d_%H%M%S')}.pdf"
        path     = os.path.join(REPORTS_DIR, filename)
        pdf.output(path)
        return filename
    except Exception as e:
        print(f"Error in generate_pdf_report: {e}")
        raise e