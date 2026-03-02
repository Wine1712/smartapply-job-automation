import streamlit as st
import pandas as pd
from datetime import date, datetime, timedelta
from dateutil.parser import parse as dtparse

from db import (
    init_db,
    insert_application,
    fetch_by_id,
    update_application,
    delete_application,
    create_user,
    verify_user,
    fetch_user_by_username,
    fetch_all_by_user,
    fetch_company_history,
)
from reminders import due_followups

st.set_page_config(page_title="SmartApply – Job Tracker", page_icon="📌", layout="wide")

STATUSES = ["Applied", "Screening", "Interview", "Assessment", "Offer", "Rejected", "Closed"]
JOB_TYPES = ["Full-time", "Part-time", "Casual", "Contract", "Internship", "Other"]


def iso_date(d: date) -> str:
    return datetime(d.year, d.month, d.day).isoformat()


def to_date(v: str) -> date:
    try:
        return datetime.fromisoformat(v).date()
    except Exception:
        return dtparse(v).date()


# ---------------- DB init ----------------
init_db()

# ---------------- Session state ----------------
if "user" not in st.session_state:
    st.session_state.user = None


# ---------------- Auth UI ----------------
def login_ui():
    st.title("📌 SmartApply")
    st.caption("Login to manage your job applications securely.")

    tab1, tab2 = st.tabs(["Login", "Create account"])

    with tab1:
        u = st.text_input("Username", key="login_user")
        p = st.text_input("Password", type="password", key="login_pass")
        if st.button("Login"):
            user = verify_user(u, p)
            if user:
                st.session_state.user = user
                st.success("Logged in ✅")
                st.rerun()
            else:
                st.error("Invalid username or password.")

    with tab2:
        u2 = st.text_input("New username", key="reg_user")
        p2 = st.text_input("New password", type="password", key="reg_pass")
        p3 = st.text_input("Confirm password", type="password", key="reg_pass2")
        if st.button("Create account"):
            if not u2.strip() or not p2:
                st.error("Username and password are required.")
            elif p2 != p3:
                st.error("Passwords do not match.")
            elif fetch_user_by_username(u2):
                st.error("Username already exists.")
            else:
                create_user(u2, p2)
                st.success("Account created ✅ Please login from the Login tab.")


if st.session_state.user is None:
    login_ui()
    st.stop()

user_id = int(st.session_state.user["id"])
username = st.session_state.user.get("username", "user")

# ---------------- Sidebar ----------------
with st.sidebar:
    st.markdown("### 👤 Account")
    st.write(f"Logged in as: **{username}**")
    if st.button("Logout"):
        st.session_state.user = None
        st.rerun()

# ---------------- Load data for this user ----------------
apps = fetch_all_by_user(user_id)
df = pd.DataFrame(apps) if apps else pd.DataFrame(columns=[
    "id", "company", "role", "location", "job_link", "source",
    "status", "applied_date", "followup_date", "notes",
    "created_at", "updated_at", "user_id", "job_type"
])

# ---------------- Header ----------------
st.title("📌 SmartApply – Automated Job Application Tracker")

# ---------------- KPIs ----------------
col1, col2, col3, col4 = st.columns(4)
total = len(df)
applied = int((df["status"] == "Applied").sum()) if total else 0
in_process = int(df["status"].isin(["Screening", "Interview", "Assessment"]).sum()) if total else 0
offers = int((df["status"] == "Offer").sum()) if total else 0

col1.metric("Total", total)
col2.metric("Applied", applied)
col3.metric("In Process", in_process)
col4.metric("Offers", offers)

# ---------------- Alarm system ----------------
st.divider()
st.subheader("⏰ Alarm: Follow-ups")

today = date.today()
soon_days = 3

overdue, soon = [], []
for a in apps:
    if a.get("status") in {"Rejected", "Offer", "Closed"}:
        continue
    try:
        fd = datetime.fromisoformat(a["followup_date"]).date()
    except Exception:
        continue

    if fd < today:
        overdue.append(a)
    elif today <= fd <= (today + timedelta(days=soon_days)):
        soon.append(a)

c1, c2 = st.columns(2)
with c1:
    st.markdown("#### 🔥 Overdue")
    if overdue:
        st.dataframe(pd.DataFrame(overdue)[["company", "role", "status", "followup_date", "job_link"]], use_container_width=True)
    else:
        st.info("No overdue follow-ups. ✅")

with c2:
    st.markdown(f"#### ✅ Due in next {soon_days} days")
    if soon:
        st.dataframe(pd.DataFrame(soon)[["company", "role", "status", "followup_date", "job_link"]], use_container_width=True)
    else:
        st.info("No follow-ups due soon. ✅")

# Also show "due today or earlier" summary using your existing helper
st.markdown("#### 📌 Due list (today or earlier)")
due = due_followups(apps)
if due:
    st.dataframe(pd.DataFrame(due)[["company", "role", "status", "followup_date", "job_link"]], use_container_width=True)
else:
    st.success("Nothing due today. 🎉")

# ---------------- Main layout ----------------
st.divider()
left, right = st.columns([1.1, 1.9])

# -------- Add form --------
with left:
    st.subheader("➕ Add new application")

    with st.form("add_form", clear_on_submit=True):
        company = st.text_input("Company *")
        role = st.text_input("Role *")
        job_type = st.selectbox("Job type", JOB_TYPES, index=0)
        location = st.text_input("Location")
        job_link = st.text_input("Job link (URL)")
        source = st.selectbox("Source", ["LinkedIn", "Seek", "Indeed", "Company Website", "Referral", "Other"], index=0)
        status = st.selectbox("Status", STATUSES, index=0)

        applied_date = st.date_input("Applied date", value=today)
        followup_days = st.number_input("Follow up in (days)", min_value=1, max_value=60, value=7)
        followup_date = applied_date + timedelta(days=int(followup_days))

        notes = st.text_area("Notes")

        submitted = st.form_submit_button("Add")

        if submitted:
            if not company.strip() or not role.strip():
                st.error("Company and Role are required.")
            else:
                # Duplicate warning (company history)
                history = fetch_company_history(user_id, company.strip())
                if history:
                    st.warning("⚠️ You already applied to this company before. History below (you can still add a new one):")
                    st.dataframe(pd.DataFrame(history), use_container_width=True)

                new_id = insert_application({
                    "company": company,
                    "role": role,
                    "job_type": job_type,
                    "location": location,
                    "job_link": job_link,
                    "source": source,
                    "status": status,
                    "applied_date": iso_date(applied_date),
                    "followup_date": iso_date(followup_date),
                    "notes": notes,
                    "user_id": user_id,
                })
                st.success(f"Added application #{new_id}")
                st.rerun()

# -------- Table + Edit --------
with right:
    st.subheader("📋 Applications")

    if total == 0:
        st.warning("No applications yet. Add one on the left.")
    else:
        # Filters
        f1, f2, f3, f4 = st.columns([1, 1, 1, 2])
        with f1:
            status_filter = st.multiselect("Status", STATUSES, default=[])
        with f2:
            jobtype_filter = st.multiselect("Job type", JOB_TYPES, default=[])
        with f3:
            source_filter = st.multiselect("Source", sorted(df["source"].dropna().unique().tolist()), default=[])
        with f4:
            q = st.text_input("Search (company / role)", value="")

        view = df.copy()

        if status_filter:
            view = view[view["status"].isin(status_filter)]
        if jobtype_filter:
            view = view[view["job_type"].fillna("").isin(jobtype_filter)]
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
            view[["id", "company", "role", "job_type", "location", "source", "status", "applied_date", "followup_date", "job_link"]],
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### ✏️ Edit / Close / Delete")
        default_id = int(view["id"].iloc[0]) if len(view) else 1
        selected_id = st.number_input("Enter application ID", min_value=1, value=default_id)
        app = fetch_by_id(int(selected_id))

        if not app:
            st.error("ID not found.")
        else:
            with st.form("edit_form"):
                e_company = st.text_input("Company", value=app["company"])
                e_role = st.text_input("Role", value=app["role"])
                e_jobtype = st.selectbox(
                    "Job type",
                    JOB_TYPES,
                    index=JOB_TYPES.index(app.get("job_type") or "Full-time") if (app.get("job_type") in JOB_TYPES) else 0
                )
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
                        "company": e_company.strip(),
                        "role": e_role.strip(),
                        "job_type": e_jobtype,
                        "location": e_location.strip(),
                        "job_link": e_job_link.strip(),
                        "source": e_source.strip(),
                        "status": e_status,
                        "applied_date": iso_date(e_applied),
                        "followup_date": iso_date(e_followup),
                        "notes": e_notes.strip(),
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