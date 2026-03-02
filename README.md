# SmartApply – Automated Job Application Tracker (Python)

A small real-life project that helps track job applications and follow-ups using a clean UI dashboard.

## Features
- Streamlit dashboard UI
- SQLite database (local)
- Add / edit / delete job applications
- Follow-up reminders (due list)

## Tech Stack
- Python
- Streamlit
- SQLite
- Pandas

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows

pip install -r requirements.txt
streamlit run app.py
