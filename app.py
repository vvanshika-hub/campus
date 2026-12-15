"""Run with: python -m streamlit run app.py

Campus restores private saved inserts from Supabase into SQLite on each visit.
The two fact tables and dropdowns read the resulting SQL tables.
The optional MySQL mode writes directly to the configured database.
To read an existing MySQL database, run the SQL in Workbench first and add
host, port, user, password and database = "college_db" under [mysql] in
Streamlit Secrets. Keep credentials out of the repository.
"""
import json
import re
import sqlite3
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from contextlib import closing

import streamlit as st


# The same SQL sets up the in-memory demo and the downloadable Workbench script.
MASTER_SQL = """CREATE DATABASE college_db;
USE college_db;

-- 1. DEPARTMENT MASTER TABLE
CREATE TABLE tb_dept (
    D_ID INT PRIMARY KEY,
    D_Name VARCHAR(50) NOT NULL UNIQUE
);

-- 2. FACULTY MASTER TABLE
CREATE TABLE tb_faculty (
    F_ID INT PRIMARY KEY,
    F_Name VARCHAR(100) NOT NULL,
    F_Dept INT,
    FOREIGN KEY (F_Dept) REFERENCES tb_dept(D_ID)
);

-- 3. SUBJECT MASTER TABLE
CREATE TABLE tb_subject (
    S_ID INT PRIMARY KEY,
    S_Name VARCHAR(100) NOT NULL UNIQUE,
    Semester INT NOT NULL
);

-- 4. STUDENT MASTER TABLE
CREATE TABLE tb_students (
    S_Rno BIGINT PRIMARY KEY,
    S_Name VARCHAR(100) NOT NULL,
    S_Class VARCHAR(20) NOT NULL,
    S_Add VARCHAR(150),
    S_Gender VARCHAR(20),
    S_City VARCHAR(50)
);

-- INSERT DEPARTMENTS
INSERT INTO tb_dept VALUES
(1, 'CSE'),
(2, 'AIML'),
(3, 'AIFT'),
(4, 'ECE'),
(5, 'IT');

-- INSERT FACULTY
INSERT INTO tb_faculty VALUES
(101, 'Rajesh Sharma', 1),
(102, 'Priya Verma', 2),
(103, 'Amit Kumar', 3),
(104, 'Neha Singh', 4),
(105, 'Rahul Mehta', 5);

-- INSERT SUBJECTS
INSERT INTO tb_subject VALUES
(201, 'Python Programming', 1),
(202, 'Database Management System', 3),
(203, 'Data Structures', 3),
(204, 'Statistics and Data Engineering', 3),
(205, 'Operating System', 3),
(206, 'Front End Engineering', 3);

-- INSERT STUDENTS
INSERT INTO tb_students VALUES
(1001, 'Mansi Gupta', 'G7', 'Sector 17', 'Female', 'Chandigarh'),
(1002, 'Aarav Sharma', 'G7', 'Sector 22', 'Male', 'Chandigarh'),
(1003, 'Simran Kaur', 'G7', 'Model Town', 'Female', 'Ludhiana'),
(1004, 'Rohan Verma', 'G8', 'Sector 15', 'Male', 'Rajpura'),
(1005, 'Ananya Singh', 'G8', 'Urban Estate', 'Female', 'Patiala');"""

FACT_DDL = """-- FACT 1: one group membership per student per semester.
CREATE TABLE tb_fact1 (
    Semester INT NOT NULL CHECK (Semester BETWEEN 1 AND 8),
    S_Class VARCHAR(20) NOT NULL,
    S_Rno BIGINT NOT NULL,
    PRIMARY KEY (Semester, S_Rno),
    FOREIGN KEY (S_Rno) REFERENCES tb_students(S_Rno)
);

-- FACT 2: each row assigns a teacher to a subject for a group.
-- The two-column foreign key keeps a subject in the correct semester.
CREATE UNIQUE INDEX uq_subject_semester ON tb_subject (S_ID, Semester);
CREATE TABLE tb_fact2 (
    Semester INT NOT NULL CHECK (Semester BETWEEN 1 AND 8),
    S_Class VARCHAR(20) NOT NULL,
    S_ID INT NOT NULL,
    F_ID INT NOT NULL,
    PRIMARY KEY (Semester, S_Class, S_ID, F_ID),
    FOREIGN KEY (S_ID, Semester) REFERENCES tb_subject(S_ID, Semester),
    FOREIGN KEY (F_ID) REFERENCES tb_faculty(F_ID)
);"""

SAMPLE_SQL = """-- Additional sample subjects and assignments for the classroom demonstration.
-- The 21 records in the original four tables are preserved.
INSERT INTO tb_subject (S_ID, S_Name, Semester) VALUES
(207, 'Engineering Mathematics', 1),
(208, 'Digital Logic', 1),
(209, 'Object Oriented Programming', 2),
(210, 'Discrete Mathematics', 2),
(211, 'Computer Organization', 2),
(212, 'Computer Networks', 4),
(213, 'Design and Analysis of Algorithms', 4),
(214, 'Software Engineering', 4),
(215, 'Machine Learning', 5),
(216, 'Cloud Computing', 5),
(217, 'Data Mining', 5),
(218, 'Artificial Intelligence', 6),
(219, 'Distributed Systems', 6),
(220, 'Internet of Things', 6),
(221, 'Deep Learning', 7),
(222, 'Big Data Analytics', 7),
(223, 'Natural Language Processing', 7),
(224, 'Capstone Project', 8),
(225, 'Industrial Training', 8),
(226, 'Research Methodology', 8);

-- A group like 3G7 is the G7 cohort in semester 3.
INSERT INTO tb_fact1 (Semester, S_Class, S_Rno) VALUES
(1, '1G7', 1001),
(1, '1G7', 1002),
(1, '1G7', 1003),
(1, '1G8', 1004),
(1, '1G8', 1005),
(2, '2G7', 1001),
(2, '2G7', 1002),
(2, '2G7', 1003),
(2, '2G8', 1004),
(2, '2G8', 1005),
(3, '3G7', 1001),
(3, '3G7', 1002),
(3, '3G7', 1003),
(3, '3G8', 1004),
(3, '3G8', 1005),
(4, '4G7', 1001),
(4, '4G7', 1002),
(4, '4G7', 1003),
(4, '4G8', 1004),
(4, '4G8', 1005),
(5, '5G7', 1001),
(5, '5G7', 1002),
(5, '5G7', 1003),
(5, '5G8', 1004),
(5, '5G8', 1005),
(6, '6G7', 1001),
(6, '6G7', 1002),
(6, '6G7', 1003),
(6, '6G8', 1004),
(6, '6G8', 1005),
(7, '7G7', 1001),
(7, '7G7', 1002),
(7, '7G7', 1003),
(7, '7G8', 1004),
(7, '7G8', 1005),
(8, '8G7', 1001),
(8, '8G7', 1002),
(8, '8G7', 1003),
(8, '8G8', 1004),
(8, '8G8', 1005);

INSERT INTO tb_fact2 (Semester, S_Class, S_ID, F_ID) VALUES
(1, '1G7', 201, 101),
(1, '1G7', 207, 102),
(1, '1G8', 201, 105),
(1, '1G8', 208, 104),
(2, '2G7', 209, 102),
(2, '2G7', 210, 101),
(2, '2G8', 210, 103),
(2, '2G8', 211, 104),
(3, '3G7', 202, 102),
(3, '3G7', 203, 101),
(3, '3G7', 204, 102),
(3, '3G8', 203, 103),
(3, '3G8', 205, 104),
(3, '3G8', 206, 105),
(4, '4G7', 212, 104),
(4, '4G7', 213, 101),
(4, '4G8', 212, 105),
(4, '4G8', 214, 103),
(5, '5G7', 215, 102),
(5, '5G7', 216, 105),
(5, '5G8', 216, 101),
(5, '5G8', 217, 103),
(6, '6G7', 218, 102),
(6, '6G7', 219, 101),
(6, '6G8', 219, 105),
(6, '6G8', 220, 104),
(7, '7G7', 221, 102),
(7, '7G7', 222, 103),
(7, '7G8', 222, 101),
(7, '7G8', 223, 105),
(8, '8G7', 224, 101),
(8, '8G7', 224, 102),
(8, '8G7', 225, 105),
(8, '8G8', 224, 104),
(8, '8G8', 226, 103);"""

REPORT_SQL = """-- DISPLAY ALL TABLES
SELECT * FROM tb_dept;
SELECT * FROM tb_faculty;
SELECT * FROM tb_subject;
SELECT * FROM tb_students;

-- FETCH G7 STUDENTS
SELECT * FROM tb_students
WHERE S_Class = 'G7';

-- FACT 1: list students for semester 3, group 3G7
SELECT a.Semester, a.S_Class, s.S_Rno, s.S_Name
FROM tb_fact1 a JOIN tb_students s ON s.S_Rno = a.S_Rno
WHERE a.Semester = 3 AND a.S_Class = '3G7'
ORDER BY s.S_Rno;

-- FACT 2: the subjects and teachers allocated to semester 2, group 2G7
SELECT a.Semester, a.S_Class, s.S_Name AS Subject, f.F_Name AS Faculty
FROM tb_fact2 a JOIN tb_subject s ON s.S_ID = a.S_ID
JOIN tb_faculty f ON f.F_ID = a.F_ID
WHERE a.Semester = 2 AND a.S_Class = '2G7'
ORDER BY s.S_ID, f.F_ID;"""


# The Supabase publishable key identifies this app. It cannot read other workspaces.
# Row policies check a 256-bit workspace key, which is never in a query string.
CLOUD_URL = "https://yzubjlwnyidapuyobmbv.supabase.co/rest/v1/campus_entries"
PUBLISHABLE_KEY = "sb_publishable_MI4XaJrvxwsXDB2P7zk-uQ_TwA5wwcz"
COLUMNS = {
    "tb_dept": ("D_ID", "D_Name"),
    "tb_faculty": ("F_ID", "F_Name", "F_Dept"),
    "tb_subject": ("S_ID", "S_Name", "Semester"),
    "tb_students": ("S_Rno", "S_Name", "S_Class", "S_Add", "S_Gender", "S_City"),
    "tb_heads": ("D_ID", "F_ID"),
    "tb_fact1": ("Semester", "S_Class", "S_Rno"),
    "tb_fact2": ("Semester", "S_Class", "S_ID", "F_ID"),
}
RECORDS = {
    "tb_dept": "Department", "tb_faculty": "Faculty", "tb_subject": "Subject",
    "tb_students": "Student", "tb_heads": "Department head",
    "tb_fact1": "Fact 1 · Student list", "tb_fact2": "Fact 2 · Subject allocation"
}
HEAD_DDL = """CREATE TABLE IF NOT EXISTS tb_heads (
    D_ID INT PRIMARY KEY,
    F_ID INT NOT NULL UNIQUE,
    FOREIGN KEY (D_ID) REFERENCES tb_dept(D_ID),
    FOREIGN KEY (F_ID) REFERENCES tb_faculty(F_ID)
);"""


class SaveError(Exception):
    pass


def fields_for(table, values):
    if table not in COLUMNS or not isinstance(values, dict) or set(values) != set(COLUMNS[table]):
        raise ValueError("Check the fields for this record.")
    lengths = {"D_Name": 50, "F_Name": 100, "S_Name": 100, "S_Class": 20,
               "S_Add": 150, "S_Gender": 20, "S_City": 50}
    result = {}
    for col in COLUMNS[table]:
        v = values[col]
        if col in lengths:
            if not isinstance(v, str):
                raise ValueError("Please fill in the text fields.")
            v = v.strip()
            if not v and col not in ("S_Add", "S_City", "S_Gender"):
                raise ValueError("A name or group cannot be empty.")
            if len(v) > lengths[col] or "\0" in v:
                raise ValueError(f"Check {col}. Its limit is {lengths[col]} characters.")
            if col == "S_Class":
                v = v.upper()
        elif type(v) is not int or not 1 <= v <= (9999999999 if col == "S_Rno" else 2147483647):
            raise ValueError("Choose a value for each dropdown and use positive IDs.")
        if col == "Semester" and v > 8:
            raise ValueError("Choose a semester from 1 to 8.")
        result[col] = v
    return result


def apply_insert(db, table, values):
    """Validate links, bind parameters and insert one row. Caller owns the transaction."""
    data = fields_for(table, values)
    if table == "tb_heads":
        if not fetch(db, "SELECT 1 FROM tb_faculty WHERE F_ID=? AND F_Dept=?",
                     (data["F_ID"], data["D_ID"])):
            raise ValueError("Choose a faculty member in this department.")
    if table == "tb_fact1":
        if fetch(db, "SELECT 1 FROM tb_fact1 WHERE S_Rno=? AND Semester=?",
                 (data["S_Rno"], data["Semester"])):
            raise ValueError("This student already belongs to a group in this semester.")
    if table == "tb_fact2":
        if data["S_Class"] not in groups_for(db, data["Semester"], 1):
            raise ValueError("Add a student to this semester and group in Fact 1 first.")
        if not fetch(db, "SELECT 1 FROM tb_subject WHERE S_ID=? AND Semester=?",
                     (data["S_ID"], data["Semester"])):
            raise ValueError("Choose a subject from this semester.")
    if table in ("tb_dept", "tb_subject"):
        name = COLUMNS[table][1]
        if fetch(db, f"SELECT 1 FROM {table} WHERE LOWER({name}) = LOWER(?)", (data[name],)):
            raise ValueError("This name is already registered.")
    marker = "?" if isinstance(db, sqlite3.Connection) else "%s"
    cols = ", ".join(COLUMNS[table])
    slots = ", ".join([marker] * len(data))
    with closing(db.cursor()) as cur:
        cur.execute(f"INSERT INTO {table} ({cols}) VALUES ({slots})", tuple(data.values()))
    return data


def illustrative_sql(table, data):
    """For the classroom SQL preview only. User values are never executed as SQL."""
    def literal(v):
        return str(v) if isinstance(v, int) else "'" + str(v).replace("'", "''") + "'"
    columns = ", ".join(COLUMNS[table])
    vals = ", ".join(literal(data[k]) for k in COLUMNS[table])
    return f"INSERT INTO {table} ({columns})\nVALUES ({vals});"


def remote(space, path, entry=None):
    if not isinstance(space, str) or not re.fullmatch(r"[a-f0-9]{64}", space):
        raise SaveError("Please reopen your workspace.")
    headers = {"apikey": PUBLISHABLE_KEY, "x-campus-workspace": space,
               "Accept": "application/json", "Content-Type": "application/json",
               "Prefer": "return=minimal", "Cache-Control": "no-store"}
    body = None if entry is None else json.dumps(entry).encode("utf-8")
    req = Request(CLOUD_URL + path, data=body, headers=headers)
    try:
        with urlopen(req, timeout=12) as response:
            if entry is not None:
                return
            return json.loads(response.read())
    except HTTPError as error:
        if error.code == 409:
            raise SaveError("Records changed in another tab. Refresh before saving again.") from None
        raise SaveError(f"Cloud storage returned {error.code}. Refresh to check your saved records.") from None
    except (OSError, ValueError):
        raise SaveError("Could not confirm the cloud connection. Refresh to check saved records before retrying.") from None


def load_history(space):
    history = []
    while True:
        page = remote(space, "?select=revision,target,fields&order=revision.asc"
                      f"&revision=gt.{len(history)}&limit=300")
        if not isinstance(page, list):
            raise SaveError("Invalid database response.")
        for entry in page:
            if entry["revision"] != len(history) + 1:
                raise SaveError("The saved record sequence is incomplete. No changes have been made.")
            history.append(entry)
        if len(page) < 300:
            return history


def workspace():
    """A browser remembers the private access code. PostgreSQL holds the records."""
    browser = st.components.v2.component(
        "campus_workspace_v1", html='<span aria-hidden="true"></span>',
        js="""
        export default function ({data, setStateValue, parentElement}) {
            const id = "campus.college_db.workspace.v1";
            let key;
            try {
                key = localStorage.getItem(id);
                if (data.restore) key = data.restore;
                if (!key || !/^[a-f0-9]{64}$/.test(key)) {
                    key = Array.from(crypto.getRandomValues(new Uint8Array(32)),
                        byte => byte.toString(16).padStart(2, "0")).join("");
                }
                if (localStorage.getItem(id) !== key) localStorage.setItem(id, key);
                if (localStorage.getItem(id) !== key) key = "blocked";
            } catch (_) {
                key = "blocked";
            }
            if (key !== data.current) setStateValue("code", key);
        }
        """
    )
    previous = st.session_state.get("campus_device", {})
    current = previous.get("code") if previous else None
    restore = st.session_state.get("_restore")
    result = browser(key="campus_device", data={"current": current, "restore": restore},
                     default={"code": None}, on_code_change=lambda: None)
    space = result.code
    if space == "blocked":
        st.error("Allow site storage in this browser to save and reopen your private records.")
        st.stop()
    if not space or (restore and restore != space):
        st.caption("Opening your saved college records…")
        st.stop()
    if restore:
        st.session_state.pop("_restore", None)
    return space


def workspace_tools(space):
    with st.expander("Your saved records · backup and recovery"):
        st.write("This browser remembers your workspace. Download your private recovery code "
                 "before clearing site data or switching browsers. Anyone with it can view and add records.")
        st.download_button("Download recovery code", data=space + "\n",
                           file_name="Campus-private-code.txt", mime="text/plain", on_click="ignore")
        with st.form("restore_workspace", clear_on_submit=True):
            other = st.text_input("Open a saved workspace", type="password",
                                  placeholder="Paste your saved recovery code here")
            submit = st.form_submit_button("Open saved records")
        if submit:
            try:
                other = other.strip().lower()
                if not re.fullmatch(r"[0-9a-f]{64}", other) or not load_history(other):
                    st.error("That code does not match a workspace with saved records.")
                else:
                    st.session_state["_restore"] = other
                    st.session_state.pop("history", None)
                    st.session_state.pop("last_save", None)
                    st.rerun()
            except SaveError as error:
                st.error(str(error))


def save_row(db, table, values, space):
    try:
        clean = apply_insert(db, table, values)
        if space:
            rows = st.session_state["history"]
            entry = {"revision": len(rows) + 1, "target": table, "fields": clean}
            remote(space, "", entry)
            rows.append(entry)
        db.commit()
    except ValueError as exc:
        db.rollback()
        st.error(str(exc))
        return
    except SaveError as exc:
        db.rollback()
        st.session_state.pop("history", None)
        st.error(str(exc))
        return
    except Exception as exc:
        db.rollback()
        if isinstance(exc, sqlite3.IntegrityError) or getattr(exc, "errno", 0) in (1062, 1452):
            st.error("This entry already exists or a linked record is missing. Check the ID and selections.")
        else:
            st.error("Save failed. Check the data and database connection.")
        return
    st.session_state["last_save"] = (table, clean)
    st.session_state["entry_version"] = st.session_state.get("entry_version", 0) + 1
    st.rerun()


SQL = "\n\n".join((MASTER_SQL, FACT_DDL, HEAD_DDL, SAMPLE_SQL, REPORT_SQL))


def demo_database():
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(MASTER_SQL.split("USE college_db;", 1)[1])
    db.executescript(FACT_DDL)
    db.executescript(HEAD_DDL)
    db.executescript(SAMPLE_SQL)
    return db


def connect():
    try:
        settings = st.secrets.to_dict().get("mysql")
    except FileNotFoundError:
        settings = None
    if settings is None:
        return demo_database(), "Cloud"
    import mysql.connector
    options = dict(settings)
    options.setdefault("database", "college_db")
    options.setdefault("connection_timeout", 8)
    return mysql.connector.connect(**options), "MySQL"


# Only these table and column names may appear in a generated SELECT.
FILTERS = {
    "tb_students": ("S_Class", "S_Gender", "S_City", "S_Name"),
    "tb_dept": ("D_Name",),
    "tb_faculty": ("F_Dept", "F_Name"),
    "tb_subject": ("Semester", "S_Name"),
}


def select_rows(db, table, **filters):
    allowed = FILTERS[table]
    if not set(filters).issubset(allowed):
        raise ValueError("Unknown filter")
    marker = "?" if isinstance(db, sqlite3.Connection) else "%s"
    query = f"SELECT * FROM {table}"
    shown = query
    clauses, examples, params = [], [], []
    for column, value in filters.items():
        if value is None:
            continue
        clauses.append(f"{column} = {marker}")
        params.append(value)
        # This readable version is only displayed. The database gets parameters.
        literal = str(value) if isinstance(value, int) else "'" + value.replace("'", "''") + "'"
        examples.append(f"{column} = {literal}")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
        shown += "\nWHERE " + " AND ".join(examples)
    with closing(db.cursor()) as cursor:
        cursor.execute(query, tuple(params))
        columns = [field[0] for field in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return rows, shown + ";"


def choices(rows, column):
    return list(dict.fromkeys(row[column] for row in rows if row[column] is not None))


def dropdown(label, items, key, all_label, names=None):
    def display(value):
        if value is None:
            return all_label
        return names[value] if names else str(value)
    return st.selectbox(label, [None, *items], format_func=display, key=key)


def show_result(db, table, total, **filters):
    rows, query = select_rows(db, table, **filters)
    st.caption(f"{table}  ·  {len(rows)} of {total} records")
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")
    else:
        st.info("No matching records. Try clearing a filter.")
    st.code(query, language="sql")


# The table names are fixed. Every selected value is sent as a SQL parameter.
FACTS = {1: "tb_fact1", 2: "tb_fact2"}


def fetch(db, sql, params=()):
    with closing(db.cursor()) as cur:
        statement = sql if isinstance(db, sqlite3.Connection) else sql.replace("?", "%s")
        cur.execute(statement, tuple(params))
        columns = [col[0] for col in cur.description]
        return [dict(zip(columns, row)) for row in cur.fetchall()]


def semesters_for(db, fact):
    rows = fetch(db, f"SELECT DISTINCT Semester FROM {FACTS[fact]} ORDER BY Semester")
    return [r["Semester"] for r in rows]


def groups_for(db, semester, fact):
    rows = fetch(db, f"""SELECT DISTINCT S_Class FROM {FACTS[fact]}
                         WHERE Semester = ? ORDER BY S_Class""", (semester,))
    return [r["S_Class"] for r in rows]


def students_for(db, semester, group):
    return fetch(db, """SELECT s.S_Rno, s.S_Name, a.Semester, a.S_Class,
                               s.S_Add, s.S_Gender, s.S_City
                        FROM tb_fact1 a
                        JOIN tb_students s ON s.S_Rno = a.S_Rno
                        WHERE a.Semester = ? AND a.S_Class = ?
                        ORDER BY s.S_Rno""", (semester, group))


def subjects_for(db, semester, group):
    rows = fetch(db, """SELECT DISTINCT s.S_ID, s.S_Name
                        FROM tb_fact2 a
                        JOIN tb_subject s ON s.S_ID = a.S_ID AND s.Semester = a.Semester
                        WHERE a.Semester = ? AND a.S_Class = ?
                        ORDER BY s.S_ID""", (semester, group))
    return {r["S_ID"]: r["S_Name"] for r in rows}


def faculty_for(db, semester, group, sid):
    rows = fetch(db, """SELECT DISTINCT f.F_ID, f.F_Name
                        FROM tb_fact2 a
                        JOIN tb_faculty f ON f.F_ID = a.F_ID
                        WHERE a.Semester = ? AND a.S_Class = ? AND a.S_ID = ?
                        ORDER BY f.F_ID""", (semester, group, sid))
    return {r["F_ID"]: r["F_Name"] for r in rows}


def allocations_for(db, semester, group, sid=None, fid=None):
    sql = """SELECT a.Semester, a.S_Class, s.S_Name AS Subject,
                    f.F_Name AS Faculty, d.D_Name AS Department
             FROM tb_fact2 a
             JOIN tb_subject s ON s.S_ID = a.S_ID AND s.Semester = a.Semester
             JOIN tb_faculty f ON f.F_ID = a.F_ID
             LEFT JOIN tb_dept d ON d.D_ID = f.F_Dept
             WHERE a.Semester = ? AND a.S_Class = ?"""
    params = [semester, group]
    if sid is not None:
        sql += " AND a.S_ID = ?"
        params.append(sid)
    if fid is not None:
        sql += " AND a.F_ID = ?"
        params.append(fid)
    return fetch(db, sql + " ORDER BY a.S_ID, a.F_ID", params)


def choose(label, options, key, names=None, default=None):
    """A new parent selection gets a fresh child widget with valid choices only."""
    values = list(options)
    index = values.index(default) if default in values else None
    return st.selectbox(
        label, values, index=index, key=key, disabled=not values,
        placeholder=f"Select {label.lower()}",
        format_func=lambda value: names.get(value, "") if names is not None else str(value),
    )


def fact_detail(db, fact, semester, group):
    table = FACTS[fact]
    with st.expander(f"View {table} records and SQL"):
        sql = f"SELECT * FROM {table} WHERE Semester = ? AND S_Class = ?"
        rows = fetch(db, sql, (semester, group))
        if rows:
            st.dataframe(rows, width="stretch", hide_index=True)
        # The SQL example is for display only.
        quoted_group = group.replace("'", "''")
        st.code(f"SELECT * FROM {table}\nWHERE Semester = {semester} "
                f"AND S_Class = '{quoted_group}';", language="sql")


def student_list(db):
    terms = semesters_for(db, 1)
    if not terms:
        st.info("No student groups are recorded in tb_fact1.")
        return
    a, b = st.columns(2)
    with a:
        term = choose("Semester", terms, "list_term", default=3 if 3 in terms else terms[0])
    with b:
        groups = groups_for(db, term, 1)
        group = choose("Group", groups, f"list_group_{term}",
                       default=groups[0] if groups else None)
    if group is None:
        st.info("Choose a semester and group to see the student list.")
        return
    rows = students_for(db, term, group)
    st.markdown(f"**{len(rows)} student{'s' if len(rows) != 1 else ''}**  ·  "
                f"Semester {term}  ·  {group}")
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch",
                     column_config={"S_Rno": "Roll no.", "S_Name": "Student",
                                    "S_Class": "Group", "S_Add": "Address",
                                    "S_Gender": "Gender", "S_City": "City"})
    else:
        st.info("No students belong to this group.")
    fact_detail(db, 1, term, group)


def subject_allocation(db):
    terms = semesters_for(db, 2)
    if not terms:
        st.info("No teaching assignments are recorded in tb_fact2.")
        return
    a, b, c, d = st.columns([1, 1, 2.1, 1.35])
    with a:
        term = choose("Semester", terms, "alloc_term", default=2 if 2 in terms else terms[0])
    with b:
        groups = groups_for(db, term, 2)
        group = choose("Group", groups, f"alloc_group_{term}",
                       default=groups[0] if groups else None)
    with c:
        subjects = subjects_for(db, term, group) if group is not None else {}
        subject = choose("Subject", subjects, f"alloc_subject_{term}_{group}", subjects)
    with d:
        teachers = faculty_for(db, term, group, subject) if subject is not None else {}
        teacher = choose("Faculty", teachers, f"alloc_faculty_{term}_{group}_{subject}",
                         teachers)
    if group is None:
        st.info("Choose a semester and group to see the allocated subjects.")
        return
    rows = allocations_for(db, term, group, subject, teacher)
    if subject is None:
        st.caption("Choose a subject to see only the faculty assigned to it for this group.")
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch",
                     column_config={"S_Class": "Group", "Subject": st.column_config.TextColumn(
                         "Subject", width="large")})
    else:
        st.info("No teaching assignments match this selection.")
    fact_detail(db, 2, term, group)



def entry_screen(db, students, departments, faculty, subjects, space):
    dept_names = {r["D_ID"]: r["D_Name"] for r in departments}
    if space:
        n = len(st.session_state["history"])
        st.caption(f"Cloud storage connected  ·  {n} saved record{'s' if n != 1 else ''} in this workspace")
    st.caption("Save departments, faculty, subjects and students first. Then build the student list in Fact 1 "
               "and assign teachers in Fact 2.")
    table = st.selectbox("Record to insert", list(RECORDS), format_func=RECORDS.get,
                         key="insert_table")
    latest = st.session_state.pop("last_save", None)
    if latest and latest[0] == table:
        st.success(f"{RECORDS[table]} saved. Your dropdowns are up to date.")
        with st.expander("View saved record and INSERT query"):
            st.dataframe([latest[1]], hide_index=True, width="stretch")
            st.code(illustrative_sql(*latest), language="sql")

    prefix = f"add_{table}_{st.session_state.get('entry_version', 0)}_"

    def number(label, rows, col, start):
        limit = 9999999999 if col == "S_Rno" else 2147483647
        suggestion = min(limit, max([r[col] for r in rows] + [start - 1]) + 1)
        return st.number_input(label, min_value=1, max_value=limit, value=suggestion,
                               step=1, key=prefix + col)

    def pick(label, options, name, placeholder, names=None):
        items = list(options)
        return st.selectbox(label, items, index=None, key=prefix + name, disabled=not items,
                            placeholder=placeholder,
                            format_func=lambda k: names.get(k, "") if names else str(k))

    def term_picker():
        return st.selectbox("Semester", list(range(1, 9)), key=prefix+"term", index=1)

    def txt(label, field, length):
        return st.text_input(label, max_chars=length, key=prefix + field)

    def teacher_picker(unit):
        teachers = {r["F_ID"]: f'{r["F_Name"]} · {r["F_ID"]}'
                    for r in faculty if r["F_Dept"] == unit}
        return pick("Faculty name", teachers, f"teacher_{unit}", "Select faculty", teachers)

    with st.container(border=True):
        if table == "tb_dept":
            a, b = st.columns([1, 2])
            with a:
                did = number("Department ID", departments, "D_ID", 1)
            with b:
                name = txt("Department name", "D_Name", 50)
            values = {"D_ID": did, "D_Name": name}
        elif table == "tb_faculty":
            a, b, c = st.columns([1, 2, 1.6])
            with a:
                fid = number("Faculty ID", faculty, "F_ID", 101)
            with b:
                name = txt("Faculty name", "F_Name", 100)
            with c:
                dept = pick("Department", dept_names, "dept", "Select department", dept_names)
            values = {"F_ID": fid, "F_Name": name, "F_Dept": dept}
        elif table == "tb_heads":
            assigned = {r["D_ID"] for r in fetch(db, "SELECT D_ID FROM tb_heads")}
            units = {k: v for k, v in dept_names.items() if k not in assigned}
            a, b = st.columns(2)
            with a:
                dept = pick("Department", units, "dept", "Select department", units)
            with b:
                fid = teacher_picker(dept) if dept is not None else pick(
                    "Faculty name", [], "empty", "Select a department first")
            if not units:
                st.info("All departments already have a head. View them under Departments.")
            elif dept is not None and not any(r["F_Dept"] == dept for r in faculty):
                st.info("Save a faculty member in this department first.")
            values = {"D_ID": dept, "F_ID": fid}
        elif table == "tb_subject":
            a, b, c = st.columns([1, 2, 1])
            with a:
                sid = number("Subject ID", subjects, "S_ID", 201)
            with b:
                name = txt("Subject name", "S_Name", 100)
            with c:
                term = term_picker()
            values = {"S_ID": sid, "S_Name": name, "Semester": term}
        elif table == "tb_students":
            a, b, c = st.columns([1, 1.7, 1])
            with a:
                roll = number("Roll number", students, "S_Rno", 1001)
            with b:
                name = txt("Student name", "S_Name", 100)
            with c:
                group = st.selectbox("Group", sorted(choices(students, "S_Class")),
                                     index=None, accept_new_options=True, key=prefix+"group",
                                     placeholder="Choose or type G9")
            a, b, c = st.columns([1, 1, 1.7])
            with a:
                gender = pick("Gender", ["Female", "Male", "Other", "Prefer not to say"],
                              "gender", "Select gender")
            with b:
                city = st.selectbox("City", sorted(choices(students, "S_City")), index=None,
                                    accept_new_options=True, key=prefix+"city",
                                    placeholder="Choose or type a city")
            with c:
                address = txt("Address (optional)", "S_Add", 150)
            st.caption("Use a group such as G7 here. Fact 1 adds the semester prefix, for example 2G7.")
            values = {"S_Rno": roll, "S_Name": name, "S_Class": group,
                      "S_Add": address, "S_Gender": gender, "S_City": city or ""}
        elif table == "tb_fact1":
            a, b, c = st.columns([1, 1.7, 1.25])
            with a:
                term = term_picker()
            existing = {r["S_Rno"] for r in fetch(db,
                        "SELECT S_Rno FROM tb_fact1 WHERE Semester=?", (term,))}
            available = {r["S_Rno"]: f'{r["S_Name"]} · {r["S_Rno"]}'
                         for r in students if r["S_Rno"] not in existing}
            with b:
                roll = pick("Student and roll number", available, f"student_{term}",
                            "Choose a student", available)
            with c:
                # A student can be in a different group in another semester.
                selected = next((r["S_Class"] for r in students if r["S_Rno"] == roll), None)
                def with_term(g):
                    return str(term) + re.sub(r"^[1-8](?=G)", "", g.strip().upper())
                groups = sorted(set(groups_for(db, term, 1)) |
                                {with_term(r["S_Class"]) for r in students})
                group = st.selectbox("Semester group", groups,
                                     index=groups.index(with_term(selected)) if selected else None,
                                     key=prefix+f"group_{term}_{roll}", disabled=not available,
                                     placeholder="Choose a group")
            if not available:
                st.info("All students already have groups in this semester. Insert a new student first.")
            else:
                st.caption("Only students without a group in the selected semester appear here.")
            values = {"Semester": term, "S_Class": group, "S_Rno": roll}
        else:
            a, b, c = st.columns([1, 1, 2])
            with a:
                term = term_picker()
            with b:
                groups = groups_for(db, term, 1)
                group = pick("Group", groups, f"group_{term}", "Select group")
            with c:
                courses = {r["S_ID"]: r["S_Name"] for r in subjects if r["Semester"] == term}
                sid = pick("Subject", courses if group else {}, f"course_{term}_{group}",
                           "Choose a subject" if group else "Select a group first", courses)
            a, b = st.columns(2)
            with a:
                dept = pick("Faculty department", dept_names, "dept", "Select department", dept_names)
            with b:
                fid = teacher_picker(dept) if dept is not None else pick(
                    "Faculty name", [], "empty", "Select a department first")
            st.caption("Groups come from Fact 1. Only subjects in this semester and faculty in the selected "
                       "department can be allocated.")
            if not groups:
                st.info("Add a student to a group in Fact 1 first.")
            elif not courses:
                st.info("Insert a subject for this semester first.")
            if dept and not any(r["F_Dept"] == dept for r in faculty):
                st.info("Add a teacher in the selected department first.")
            values = {"Semester": term, "S_Class": group, "S_ID": sid, "F_ID": fid}

        if st.button("Save record", type="primary", key=prefix+"save"):
            if any(v is None for v in values.values()):
                st.error("Please complete the required dropdowns before saving.")
            else:
                save_row(db, table, values, space)

    if space:
        history = st.session_state.get("history", [])
        if history:
            with st.expander(f"Saved entries ({len(history)})"):
                log = [{"No.": r["revision"], "Record": RECORDS[r["target"]],
                        "Values": " · ".join(str(r["fields"][c]) for c in COLUMNS[r["target"]])}
                       for r in reversed(history)]
                st.dataframe(log, width="stretch", hide_index=True)
                st.download_button("Download saved entries", json.dumps(history, indent=2, ensure_ascii=False),
                                   "Campus-saved-entries.json", mime="application/json", on_click="ignore")
        workspace_tools(space)


def render(db, source, space=None):
    students, _ = select_rows(db, "tb_students")
    departments, _ = select_rows(db, "tb_dept")
    faculty, _ = select_rows(db, "tb_faculty")
    subjects, _ = select_rows(db, "tb_subject")
    dept_names = {r["D_ID"]: r["D_Name"] for r in departments}

    st.title("College records")
    if source == "Cloud":
        st.caption("college_db  ·  Cloud saves enabled  ·  Sample allocations for semesters 1–8")
    else:
        st.caption("college_db  ·  MySQL")

    ready = True
    if source == "MySQL":
        try:
            for table in (*FACTS.values(), "tb_heads"):
                fetch(db, f"SELECT 1 FROM {table} LIMIT 1")
        except Exception as error:
            if getattr(error, "errno", None) != 1146:
                raise
            ready = False
            st.warning("Some tables are missing in MySQL. Create any missing fact tables and "
                       "the department heads table before inserting records.")
            with st.expander("MySQL setup for missing tables"):
                st.code("USE college_db;\n" + HEAD_DDL + "\n" + FACT_DDL, language="sql")

    first, second, insert, *tabs = st.tabs([
        "Fact 1 · Student List", "Fact 2 · Subject Allocation", "Insert",
        "Students", "Departments", "Faculty", "Subjects"
    ])
    if ready:
        with first:
            student_list(db)
        with second:
            subject_allocation(db)
        with insert:
            entry_screen(db, students, departments, faculty, subjects, space)
    else:
        with insert:
            st.info("Finish the database setup above before saving.")

    with tabs[0]:
        a, b, c, d = st.columns([1, 1, 1.25, 1.35])
        with a:
            group = dropdown("Group (S_Class)", choices(students, "S_Class"),
                             "group", "All groups")
        with b:
            gender = dropdown("Gender", choices(students, "S_Gender"), "gender", "All genders")
        with c:
            city = dropdown("City", choices(students, "S_City"), "city", "All cities")
        with d:
            student = dropdown("Student name", choices(students, "S_Name"),
                               "student", "All students")
        show_result(db, "tb_students", len(students), S_Class=group,
                    S_Gender=gender, S_City=city, S_Name=student)

    with tabs[1]:
        head_rows = fetch(db, """SELECT d.D_ID, d.D_Name, f.F_Name AS Department_Head,
                                      h.F_ID AS Head_ID
                               FROM tb_dept d LEFT JOIN tb_heads h ON d.D_ID = h.D_ID
                               LEFT JOIN tb_faculty f ON h.F_ID = f.F_ID
                               ORDER BY d.D_ID""") if ready else []
        a, b = st.columns(2)
        with a:
            dept = dropdown("Department", list(dept_names), "dept", "All departments", dept_names)
        with b:
            heads = {r["Head_ID"]: r["Department_Head"] for r in head_rows
                     if r["Head_ID"] is not None and (dept is None or dept == r["D_ID"])}
            head = dropdown("Department head", list(heads), f"filter_head_{dept}", "All heads", heads)
        if ready:
            selected = [{"D_ID": r["D_ID"], "D_Name": r["D_Name"],
                         "Department head": r["Department_Head"] or "Unassigned"}
                        for r in head_rows if (dept is None or r["D_ID"] == dept)
                        and (head is None or r["Head_ID"] == head)]
            st.dataframe(selected, hide_index=True, width="stretch")
            st.caption("Use Insert → Department head to save a teacher as head of their department.")
            st.code("SELECT d.D_ID, d.D_Name, f.F_Name AS Department_Head\n"
                    "FROM tb_dept d LEFT JOIN tb_heads h ON d.D_ID = h.D_ID\n"
                    "LEFT JOIN tb_faculty f ON h.F_ID = f.F_ID;", language="sql")
        else:
            show_result(db, "tb_dept", len(departments), D_Name=dept_names.get(dept))

    with tabs[2]:
        a, b = st.columns(2)
        with a:
            unit = dropdown("Department", list(dept_names), "faculty_dept",
                            "All departments", dept_names)
        with b:
            eligible = [r for r in faculty if unit is None or r["F_Dept"] == unit]
            teacher = dropdown("Teacher name", choices(eligible, "F_Name"),
                               f"teacher_{unit}", "All teachers")
        show_result(db, "tb_faculty", len(faculty), F_Dept=unit, F_Name=teacher)

    with tabs[3]:
        a, b = st.columns([1, 2])
        with a:
            semester = dropdown("Semester", sorted(choices(subjects, "Semester")),
                                "semester", "All semesters")
        with b:
            available = [r for r in subjects if semester is None or r["Semester"] == semester]
            subject = dropdown("Subject name", choices(available, "S_Name"),
                               f"subject_{semester}", "All subjects")
        show_result(db, "tb_subject", len(subjects), Semester=semester, S_Name=subject)


    with st.expander("MySQL setup · master tables, department heads and both fact tables"):
        st.caption("For a new college_db database. The additional subject and allocation rows are sample data.")
        st.download_button("Download SQL", SQL, file_name="college_db.sql", mime="text/plain")
        st.code(SQL, language="sql")


def main():
    st.set_page_config(page_title="College records", page_icon="🎓", layout="wide")
    st.markdown("""<style>
    .block-container {max-width:1220px; padding-top:3.5rem; padding-bottom:2rem}
    [data-testid="stHeadingWithActionElements"] h1 {letter-spacing:-.035em}
    [data-baseweb="tab-list"] {gap:1.2rem}
    [data-baseweb="tab-panel"] {padding-top:1.25rem}
    [data-baseweb="tab"][aria-selected="true"] p {font-weight:650}
    [data-testid="stDataFrame"] {margin-bottom:.4rem}
    @media(max-width:760px) {
        .block-container {padding-inline:1.2rem}
        [data-baseweb="tab-list"] {gap:1rem}
    }
    </style>""", unsafe_allow_html=True)
    try:
        db, source = connect()
    except Exception as error:
        st.error(f"Could not open college_db ({type(error).__name__}). Check your database settings in Secrets.")
        return
    with closing(db):
        try:
            space = None
            if source == "Cloud":
                space = workspace()
                if st.session_state.get("_active") != space or "history" not in st.session_state:
                    st.session_state["history"] = load_history(space)
                    st.session_state["_active"] = space
                history = st.session_state["history"]
                for entry in history:
                    apply_insert(db, entry["target"], entry["fields"])
                db.commit()
            render(db, source, space)
        except SaveError as exc:
            st.error(str(exc))
            if st.button("Retry connection"):
                st.rerun()
        except (ValueError, sqlite3.IntegrityError):
            st.error("Could not restore a saved record. No cloud records were deleted.")
            if space:
                workspace_tools(space)
        except Exception as error:
            if type(error).__module__.startswith(("mysql.", "sqlite3")):
                st.error("Check the tables and columns in college_db against the classroom SQL.")
            else:
                raise


if __name__ == "__main__":
    main()
