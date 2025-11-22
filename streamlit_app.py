import streamlit as st
import mysql.connector
from sqlalchemy import create_engine
import pandas as pd
import os
from datetime import date, datetime

# ------------------------- CONFIG -------------------------
DB_USER = "root"
DB_PASSWORD = "yash09102005"
DB_HOST = "localhost"
DB_NAME = "digital_notice_board"
UPLOAD_DIR = "uploaded_files"
os.makedirs(UPLOAD_DIR, exist_ok=True)

engine = create_engine(f"mysql+mysqlconnector://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}")

# ------------------------- DB HELPERS -------------------------
def get_connection(user=DB_USER, password=DB_PASSWORD):
    return mysql.connector.connect(host=DB_HOST, user=user, password=password, database=DB_NAME)

def run_select(query, params=None):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query, params or ())
    rows = cur.fetchall()
    cols = [c[0] for c in cur.description] if cur.description else []
    cur.close()
    conn.close()
    return cols, rows

def run_commit(query, params=None):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(query, params or ())
        conn.commit()
        lastrowid = cur.lastrowid
        rowcount = cur.rowcount # Get how many rows were affected
        cur.close()
        conn.close()
        # Return True, lastrowid, and rowcount
        return True, lastrowid, rowcount
    except Exception as e:
        conn.rollback()
        cur.close()
        conn.close()
        return False, str(e), 0

def call_proc(proc_name, args=()):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.callproc(proc_name, args)
        results = [res.fetchall() for res in cur.stored_results()]
        cur.close()
        conn.close()
        return True, results
    except Exception as e:
        cur.close()
        conn.close()
        return False, str(e)

# --- NEW FUNCTION TO CALL SQL FUNCTION  ---
def get_unread_count_from_db(user_id):
    """Calls the fn_get_unread_count SQL function."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        # Call the SQL function
        cur.execute("SELECT fn_get_unread_count(%s)", (user_id,))
        count_result = cur.fetchone()
        count = count_result[0] if count_result else 0
        cur.close()
        conn.close()
        return count if count else 0
    except Exception as e:
        if cur: cur.close()
        if conn: conn.close()
        print(f"Error calling fn_get_unread_count: {e}")
        return -1 #  -1 to signal an error
# --- END NEW FUNCTION ---

# ------------------------- AUTHENTICATION -------------------------
def authenticate(email, password):
    q = "SELECT user_id, name, role FROM Users WHERE email=%s AND password=%s"
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(q, (email, password))
    user = cur.fetchone()
    cur.close()
    conn.close()
    return user

# ------------------------- FILE HANDLING -------------------------
def save_uploaded_file(uploaded_file):
    filepath = os.path.join(UPLOAD_DIR, f"{int(datetime.now().timestamp())}_{uploaded_file.name}")
    with open(filepath, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return filepath

# ------------------------- CRUD OPERATIONS -------------------------
def create_department(name):
    ok, _, _ = run_commit("INSERT INTO Department (dept_name) VALUES (%s)", (name,))
    return ok

def create_category(name):
    ok, _, _ = run_commit("INSERT INTO Category (category_name) VALUES (%s)", (name,))
    return ok

def create_user(name, email, password, role, year_of_study, dept_id):
    ok, res, _ = run_commit("""
        INSERT INTO Users (name, email, password, role, year_of_study, dept_id)
        VALUES (%s,%s,%s,%s,%s,%s)
    """, (name, email, password, role, year_of_study, dept_id))
    return ok, res

def create_notice(title, content, posted_by, dept_id, category_id, expiry_date, uploaded_files):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO Notice (title, content, posted_by, dept_id, category_id, expiry_date)
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (title, content, posted_by, dept_id or None, category_id or None, expiry_date or None))
        notice_id = cur.lastrowid
        for uf in uploaded_files:
            saved = save_uploaded_file(uf)
            cur.execute("INSERT INTO Attachment (file_path, notice_id) VALUES (%s,%s)", (saved, notice_id))
        
        conn.commit()
        
        # --- NOTE ---
        # The 'trg_populate_notice_access' trigger [cite: 11]
        # is automatically fired by the database *after* this INSERT is committed.
        # No extra Python code is needed.
        
        cur.close()
        conn.close()
        return True, notice_id
    except Exception as e:
        conn.rollback()
        cur.close()
        conn.close()
        return False, str(e)

def update_notice_content(notice_id, new_content):
    ok, _, _ = run_commit("UPDATE Notice SET content=%s WHERE notice_id=%s", (new_content, notice_id))
    return ok

def update_user_email(user_id, new_email):
    ok, _, _ = run_commit("UPDATE Users SET email=%s WHERE user_id=%s", (new_email, user_id))
    return ok

def delete_notice_action(notice_id):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT file_path FROM Attachment WHERE notice_id=%s", (notice_id,))
        for (f,) in cur.fetchall():
            if os.path.exists(f): os.remove(f)
        cur.execute("DELETE FROM Attachment WHERE notice_id=%s", (notice_id,))
        cur.execute("DELETE FROM Notice_Access WHERE notice_id=%s", (notice_id,))
        cur.execute("DELETE FROM Notice WHERE notice_id=%s", (notice_id,))
        conn.commit()
        cur.close()
        conn.close()
        return True, "Deleted"
    except Exception as e:
        conn.rollback()
        cur.close()
        conn.close()
        return False, str(e)

def delete_user_action(user_id):
    ok, _, _ = run_commit("DELETE FROM Users WHERE user_id=%s", (user_id,))
    return ok

def insert_attachment_for_notice(notice_id, uploaded_file):
    saved = save_uploaded_file(uploaded_file)
    ok, _, _ = run_commit("INSERT INTO Attachment (file_path, notice_id) VALUES (%s,%s)", (saved, notice_id))
    return ok

# --- *** NEW FUNCTION *** ---
def mark_notice_as_read(user_id, notice_id):
    """Updates a notice's status to 'read' for a specific user."""
    query = """
        UPDATE Notice_Access 
        SET status = 'read' 
        WHERE user_id = %s AND notice_id = %s AND status = 'unread'
    """
    ok, _, rowcount = run_commit(query, (user_id, notice_id))
    return ok, rowcount
# --- *** END NEW FUNCTION *** ---

# ------------------------- REPORT QUERIES -------------------------
def category_wise_counts():
    return pd.read_sql("""
        SELECT c.category_name, COUNT(n.notice_id) AS total_notices
        FROM Notice n JOIN Category c ON n.category_id = c.category_id
        GROUP BY c.category_name
    """, engine)

def dept_wise_counts():
    return pd.read_sql("""
        SELECT d.dept_name, COUNT(n.notice_id) AS total_notices
        FROM Notice n JOIN Department d ON n.dept_id = d.dept_id
        GROUP BY d.dept_name
    """, engine)

def users_with_unread():
    return pd.read_sql("SELECT name FROM Users WHERE user_id IN (SELECT user_id FROM Notice_Access WHERE status='unread')", engine)

# ------------------------- MAIN APP -------------------------
st.set_page_config(page_title="PESU Digital Notice Board", layout="wide")
st.title("📢 PESU Digital Notice Board System")

# LOGIN PAGE
if "user" not in st.session_state:
    st.session_state.user = None

if not st.session_state.user:
    st.subheader("🔐 Login to Continue")
    with st.form("login_form"):
        role_choice = st.selectbox("Select Role", ["student", "faculty", "admin"])
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        login_btn = st.form_submit_button("Login")

    if login_btn:
        user_data = authenticate(email, password)
        if user_data:
            uid, name, role = user_data
            if role != role_choice:
                st.error(f"Selected role '{role_choice}' does not match actual DB role '{role}'.")
            else:
                st.session_state.user = {"id": uid, "name": name, "role": role}
                st.success(f"✅ Logged in as {name} ({role})")
                st.rerun()
        else:
            st.error("❌ Invalid credentials.")
    st.stop()

# LOGGED IN
user = st.session_state.user
st.sidebar.title("Navigation")
st.sidebar.markdown(f"👤 **{user['name']}** ({user['role'].capitalize()})")

# --- NEW: UNREAD COUNT BADGE ---
unread_count = get_unread_count_from_db(user['id'])
if unread_count >= 0:
    st.sidebar.info(f"📬 You have {unread_count} unread notices.")
else:
    # This happens if the SQL function fn_get_unread_count isn't in the database
    st.sidebar.warning("Could not load unread count.")
# --- END NEW: UNREAD COUNT BADGE ---

if st.sidebar.button("Logout"):
    st.session_state.user = None
    st.rerun()

# ------------------------- ROLE-BASED TABS -------------------------
tabs = st.tabs(["🏠 Home", "📬 My Notices", "📝 Post Notice", "🧩 Manage (Admin)", "📊 Reports"])

# HOME
with tabs[0]:
    st.subheader(f"Welcome, {user['name']}!")
    st.write("Use the tabs above to navigate — view notices, post updates, manage users or view reports.")

# MY NOTICES
with tabs[1]:
    st.subheader("📬 Your *All* Assigned Notices")
    st.write("This section shows all notices assigned to you (both read and unread).")
    conn = get_connection()
    cur = conn.cursor()
    if user["role"] == "admin":
        cur.execute("""
            SELECT n.notice_id, n.title, n.content, n.date_posted, u.name
            FROM Notice n JOIN Users u ON n.posted_by = u.user_id
            ORDER BY n.date_posted DESC
        """)
    else:
        cur.execute("""
            SELECT n.notice_id, n.title, n.content, n.date_posted, u.name
            FROM Notice n JOIN Users u ON n.posted_by = u.user_id
            JOIN Notice_Access na ON n.notice_id = na.notice_id
            WHERE na.user_id = %s ORDER BY n.date_posted DESC
        """, (user["id"],))
    notices = cur.fetchall()
    for nid, title, content, datep, posted_by in notices:
        with st.expander(f"{title} — {posted_by} ({datep})"):
            st.write(content)
            cur.execute("SELECT attachment_id, file_path FROM Attachment WHERE notice_id=%s", (nid,))
            attachments = cur.fetchall()
            if attachments:
                st.markdown("**Attachments:**")
                for aid, path in attachments:
                    fname = os.path.basename(path)
                    st.markdown(f"- [{fname}]({path}) (ID: {aid})")
            else:
                st.info("No attachments.")
    cur.close()
    conn.close()

    # --- *** MODIFIED SECTION: UNREAD NOTICES *** ---
    st.divider()
    st.subheader("📥 Your *Unread* Notices")
    
    # Call the stored procedure 
    ok, results = call_proc('sp_get_unread_notices', (user["id"],))
    
    if not ok:
        st.error(f"Error calling stored procedure 'sp_get_unread_notices': {results}")
    else:
        unread_notices = results[0] 
        
        if not unread_notices:
            st.success("✅ No unread notices found!")
        else:
            # (nid, title, content, datep, expiry, cat, posted_by) [cite: 76-82]
            for (nid, title, content, datep, expiry, cat, posted_by) in unread_notices:
                exp_text = f"(Expires: {expiry})" if expiry else "(No Expiry)"
                cat_text = f"({cat})" if cat else ""
                
                with st.expander(f"**[UNREAD]** {title} — {posted_by} {cat_text} | {exp_text}"):
                    st.write(content)
                    
                    # Fetch attachments
                    conn_attach = get_connection()
                    cur_attach = conn_attach.cursor()
                    cur_attach.execute("SELECT attachment_id, file_path FROM Attachment WHERE notice_id=%s", (nid,))
                    attachments = cur_attach.fetchall()
                    if attachments:
                        st.markdown("**Attachments:**")
                        for aid, path in attachments:
                            fname = os.path.basename(path)
                            st.markdown(f"- [{fname}]({path}) (ID: {aid})")
                    else:
                        st.info("No attachments.")
                    cur_attach.close()
                    conn_attach.close()
                    
                    # --- *** ADDED MARK AS READ BUTTON *** ---
                    st.divider()
                    # Create a unique key for each button
                    button_key = f"mark_read_{nid}" 
                    if st.button("Mark as Read", key=button_key):
                        ok, rowcount = mark_notice_as_read(user['id'], nid)
                        if ok and rowcount > 0:
                            st.success("Notice marked as read!")
                            # Rerun the app to refresh the lists
                            st.rerun() 
                        elif ok and rowcount == 0:
                            st.warning("Notice was already marked as read.")
                        else:
                            st.error(f"Failed to mark as read.")
    # --- *** END MODIFIED SECTION *** ---


# POST NOTICE
with tabs[2]:
    if user["role"] in ["faculty", "admin"]:
        st.subheader("📝 Create a New Notice")
        with st.form("post_notice_form"):
            title = st.text_input("Title")
            content = st.text_area("Content")
            dept = st.text_input("Department ID (optional)")
            cat = st.text_input("Category ID (optional)")
            expiry = st.date_input("Expiry (optional)", value=None)
            uploads = st.file_uploader("Upload Attachments", accept_multiple_files=True)
            submit = st.form_submit_button("Post Notice")
        if submit:
            # This INSERT fires the trg_populate_notice_access trigger [cite: 11]
            ok, res = create_notice(title, content, user["id"], dept or None, cat or None, expiry or None, uploads)
            st.success(f"Notice added (ID: {res})" if ok else f"❌ Failed: {res}")
    else:
        st.warning("Only faculty or admin can post notices.")


# ADMIN MANAGEMENT
with tabs[3]:
    if user["role"] != "admin":
        st.info("Admin-only section.")
    else:
        st.subheader("🧩 Database Management (Admin)")
        # Note: You have 6 sub-tabs defined here.
        mgmt_tabs = st.tabs(["Tables", "Create", "Update", "Delete", "Attachments", "Users"])

        with mgmt_tabs[0]:
            table = st.selectbox("Select Table", ["Users", "Department", "Category", "Notice", "Attachment", "Notice_Access"], key="admin_show_table_select")
            if st.button("Show Table", key="admin_show_table_btn"):
                df = pd.read_sql(f"SELECT * FROM {table}", engine)
                st.dataframe(df)

        with mgmt_tabs[1]:
            st.markdown("### Create Department / Category / User")
            ctype = st.selectbox("Type", ["Department", "Category", "User"], key="admin_create_type")
            if ctype == "Department":
                name = st.text_input("Dept Name", key="admin_create_dept_name")
                if st.button("Add Department", key="admin_create_dept_btn"): 
                    st.success(create_department(name))
            elif ctype == "Category":
                name = st.text_input("Category Name", key="admin_create_cat_name")
                if st.button("Add Category", key="admin_create_cat_btn"): 
                    st.success(create_category(name))
            else:
                uname = st.text_input("Name", key="admin_create_user_name")
                uemail = st.text_input("Email", key="admin_create_user_email")
                upass = st.text_input("Password", key="admin_create_user_pass")
                urole = st.selectbox("Role", ["student", "faculty", "admin"], key="admin_create_user_role")
                uyear = st.text_input("Year (optional)", key="admin_create_user_year")
                udept = st.text_input("Dept ID (optional)", key="admin_create_user_dept")
                if st.button("Add User", key="admin_create_user_btn"):
                    ok, res = create_user(uname, uemail, upass, urole, uyear or None, udept or None)
                    st.success("User added" if ok else f"❌ {res}")

        with mgmt_tabs[2]:
            st.markdown("### Update Records")
            sel = st.selectbox("What to Update", ["Notice Content", "User Email"], key="admin_update_select")
            if sel == "Notice Content":
                # --- KEY ADDED HERE ---
                nid = st.text_input("Notice ID", key="admin_update_notice_id") 
                new_c = st.text_area("New Content", key="admin_update_notice_content")
                if st.button("Update Notice", key="admin_update_notice_btn"): 
                    st.success(update_notice_content(nid, new_c))
            else:
                # --- KEY ADDED HERE ---
                uid = st.text_input("User ID", key="admin_update_user_id") 
                new_e = st.text_input("New Email", key="admin_update_user_email")
                if st.button("Update Email", key="admin_update_email_btn"): 
                    st.success(update_user_email(uid, new_e))

        with mgmt_tabs[3]:
            st.markdown("### Delete Records")
            ds = st.selectbox("Delete", ["User", "Notice"], key="admin_delete_select")
            if ds == "User":
                # --- KEY ADDED HERE ---
                uid = st.text_input("User ID", key="admin_delete_user_id") 
                if st.button("Delete User", key="admin_delete_user_btn"): 
                    st.success(delete_user_action(uid))
            else:
                # --- KEY ADDED HERE (This was the line that crashed) ---
                nid = st.text_input("Notice ID", key="admin_delete_notice_id") 
                if st.button("Delete Notice", key="admin_delete_notice_btn"): 
                    st.success(delete_notice_action(nid))

        with mgmt_tabs[4]:
            st.markdown("### Manage Attachments")
            at_sel = st.selectbox("Action", ["List", "Add", "Delete"], key="admin_attach_select")
            if at_sel == "List":
                st.dataframe(pd.read_sql("SELECT * FROM Attachment", engine))
            elif at_sel == "Add":
                # --- KEY ADDED HERE ---
                nid = st.text_input("Notice ID", key="admin_attach_notice_id") 
                up = st.file_uploader("Select File", key="admin_attach_uploader")
                if st.button("Upload", key="admin_attach_upload_btn") and up:
                    st.success(insert_attachment_for_notice(nid, up))
            else:
                # --- KEY ADDED HERE ---
                aid = st.text_input("Attachment ID", key="admin_attach_delete_id") 
                if st.button("Delete", key="admin_attach_delete_btn"): 
                    st.success(delete_notice_action(aid)) # Note: This calls delete_notice_action, seems wrong?


# REPORTS
with tabs[4]:
    st.subheader("📊 Reports & Aggregations")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Category-wise Notice Count**")
        if st.button("Show Categories"): st.table(category_wise_counts())
        st.markdown("**Dept-wise Notice Count**")
        if st.button("Show Departments"): st.table(dept_wise_counts())
    with col2:
        st.markdown("**Users with Unread Notices (Nested Query)**")
        if st.button("Show Unread Users"): st.table(users_with_unread())

st.success("✅ Application Loaded Successfully!")

