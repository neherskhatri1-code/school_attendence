import csv
import html
import os
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

CSV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "attendance_log.csv")
HOST = "127.0.0.1"
PORT = 5000


def get_todays_records():
    today_str = datetime.now().strftime("%d/%m/%Y")
    records = []

    if not os.path.exists(CSV_FILE):
        return today_str, records

    with open(CSV_FILE, mode="r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("Date", "").strip() == today_str:
                records.append({
                    "Name": row.get("Name", "").strip(),
                    "UID": row.get("UID", "").strip(),
                    "Date": row.get("Date", "").strip(),
                    "Time": row.get("Time", "").strip(),
                    "Status": row.get("Status", "").strip(),
                })

    return today_str, records


def build_html(today_str, records):
    if records:
        rows_html = "\n".join(
            f"<tr>"
            f"<td>{html.escape(r['Name'])}</td>"
            f"<td>{html.escape(r['UID'])}</td>"
            f"<td>{html.escape(r['Date'])}</td>"
            f"<td>{html.escape(r['Time'])}</td>"
            f"<td>{html.escape(r['Status'])}</td>"
            f"</tr>"
            for r in records
        )
    else:
        rows_html = f'<tr><td colspan="5">No attendance recorded for {html.escape(today_str)} yet.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="refresh" content="5">
  <title>Offline Attendance - {html.escape(today_str)}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 32px; background: #f5f5f5; color: #111; }}
    h1 {{ margin-bottom: 6px; }}
    p {{ color: #555; margin-top: 0; }}
    table {{ width: 100%; max-width: 760px; border-collapse: collapse; background: #fff; }}
    th, td {{ border: 1px solid #ccc; padding: 10px 12px; text-align: left; }}
    th {{ background: #222; color: #fff; }}
    tr:nth-child(even) {{ background: #fafafa; }}
  </style>
</head>
<body>
  <h1>Today's Attendance ({html.escape(today_str)})</h1>
  <p>Total Present: {len(records)} &bull; Auto-refreshes every 5 seconds</p>
  <table>
    <thead>
      <tr>
        <th>Name</th>
        <th>UID</th>
        <th>Date</th>
        <th>Time</th>
        <th>Status</th>
      </tr>
    </thead>
    <tbody>
      {rows_html}
    </tbody>
  </table>
</body>
</html>"""


class AttendanceHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        today_str, records = get_todays_records()
        body = build_html(today_str, records).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), AttendanceHandler)
    print(f"Local attendance viewer running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nViewer stopped.")
        server.server_close()