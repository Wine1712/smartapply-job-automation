import streamlit as st
import pandas as pd
from datetime import date, datetime, timedelta
from dateutil.parser import parse as dtparse

from db import init_db, insert_application, fetch_all, fetch_by_id, update_application, delete_application
from reminders import due_followups

st.set_page_config(page_title="SmartApply – Job Tracker", page_icon="📌", layout="wide")

STATUSES = ["Applied", "Screening", "Interview", "Assessment", "Offer", "Rejected", "Closed"]

def iso_date(d: date) -> str:
    # store ISO datetime (date at midnight)
    return datetime(d.year, d.month, d.day).isoformat()

def to_date(v: str) -> date:
    try:
        return datetime.fromisoformat(v).date()
    except Exception:
        return dtparse(v).date()

init_db()

st.title("📌 SmartApply – Automated Job Application Tracker")

apps = fetch_all()
df = pd.DataFrame(apps) if apps else pd.DataFrame(columns=[
    "id","company","role","location","job_link","source","status","applied_date","followup_date","notes","created_at","updated_at"
])

# --- Top KPIs ---
col1, col2, col3, col4 = st.columns(4)
total = len(df)
applied = int((df["status"] == "Applied").sum()) if total else 0
interview = int(df["status"].isin(["Interview", "Screening", "Assessment"]).sum()) if total else 0
offers = int((df["status"] == "Offer").sum()) if total else 0

col1.metric("Total", total)
col2.metric("Applied", applied)
col3.metric("In Process", interview)
col4.metric("Offers", offers)

# --- Reminders (free) ---
st.divider()
st.subheader("⏰ Follow-ups due")
due = due_followups(apps)
if due:
    due_df = pd.DataFrame(due)[["company","role","status","followup_date","job_link"]]
    st.dataframe(due_df, use_container_width=True)
else:
    st.info("No follow-ups due today. ✅")

# --- Main layout ---
st.divider()
left, right = st.columns([1.1, 1.9])

with left:
    st.subheader("➕ Add new application")
    with st.form("add_form", clear_on_submit=True):
        company = st.text_input("Company *")
        role = st.text_input("Role *")
        location = st.text_input("Location")
        job_link = st.text_input("Job link (URL)")
        source = st.selectbox("Source", ["LinkedIn", "Seek", "Indeed", "Company Website", "Referral", "Other"], index=0)
        status = st.selectbox("Status", STATUSES, index=0)

        applied_date = st.date_input("Applied date", value=date.today())
        followup_days = st.number_input("Follow up in (days)", min_value=1, max_value=60, value=7)
        followup_date = applied_date + timedelta(days=int(followup_days))

        notes = st.text_area("Notes")

        submitted = st.form_submit_button("Add")
        if submitted:
            if not company.strip() or not role.strip():
                st.error("Company and Role are required.")
            else:
                new_id = insert_application({
                    "company": company,
                    "role": role,
                    "location": location,
                    "job_link": job_link,
                    "source": source,
                    "status": status,
                    "applied_date": iso_date(applied_date),
                    "followup_date": iso_date(followup_date),
                    "notes": notes,
                })
                st.success(f"Added application #{new_id}")
                st.rerun()

with right:
    st.subheader("📋 Applications")

    if total == 0:
        st.warning("No applications yet. Add one on the left.")
    else:
        # Filters
        f1, f2, f3 = st.columns([1,1,2])
        with f1:
            status_filter = st.multiselect("Filter by status", STATUSES, default=[])
        with f2:
            source_filter = st.multiselect("Filter by source", sorted(df["source"].dropna().unique().tolist()), default=[])
        with f3:
            q = st.text_input("Search (company / role)", value="")

        view = df.copy()

        if status_filter:
            view = view[view["status"].isin(status_filter)]
        if source_filter:
            view = view[view["source"].isin(source_filter)]
        if q.strip():
            qq = q.strip().lower()
            view = view[
                view["company"].fillna("").str.lower().str.contains(qq)
                | view["role"].fillna("").str.lower().str.contains(qq)
            ]

        # Pretty dates for display
        view = view.copy()
        view["applied_date"] = view["applied_date"].apply(lambda x: to_date(x).isoformat() if pd.notna(x) else "")
        view["followup_date"] = view["followup_date"].apply(lambda x: to_date(x).isoformat() if pd.notna(x) else "")

        st.dataframe(
            view[["id","company","role","location","source","status","applied_date","followup_date","job_link"]],
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### ✏️ Edit / Close / Delete")
        selected_id = st.number_input("Enter application ID", min_value=1, value=int(view["id"].iloc[0]))
        app = fetch_by_id(int(selected_id))

        if not app:
            st.error("ID not found.")
        else:
            with st.form("edit_form"):
                e_company = st.text_input("Company", value=app["company"])
                e_role = st.text_input("Role", value=app["role"])
                e_location = st.text_input("Location", value=app.get("location") or "")
                e_job_link = st.text_input("Job link", value=app.get("job_link") or "")
                e_source = st.text_input("Source", value=app.get("source") or "")
                e_status = st.selectbox("Status", STATUSES, index=STATUSES.index(app["status"]) if app["status"] in STATUSES else 0)

                e_applied = st.date_input("Applied date", value=to_date(app["applied_date"]))
                e_followup = st.date_input("Follow-up date", value=to_date(app["followup_date"]))
                e_notes = st.text_area("Notes", value=app.get("notes") or "")

                c1, c2, c3 = st.columns(3)
                save_btn = c1.form_submit_button("Save changes")
                close_btn = c2.form_submit_button("Mark as Closed")
                delete_btn = c3.form_submit_button("Delete", type="secondary")

                if save_btn:
                    update_application(int(selected_id), {
                        "company": e_company,
                        "role": e_role,
                        "location": e_location,
                        "job_link": e_job_link,
                        "source": e_source,
                        "status": e_status,
                        "applied_date": iso_date(e_applied),
                        "followup_date": iso_date(e_followup),
                        "notes": e_notes,
                    })
                    st.success("Updated.")
                    st.rerun()

                if close_btn:
                    update_application(int(selected_id), {"status": "Closed"})
                    st.success("Marked as Closed.")
                    st.rerun()

                if delete_btn:
                    delete_application(int(selected_id))
                    st.success("Deleted.")
                    st.rerun()