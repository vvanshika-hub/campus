"""Run with: python -m streamlit run app.py

The default demo uses the supplied SQL in memory. No external files are needed.
To read an existing MySQL database, run the SQL in Workbench first and add
host, port, user, password and database = "college_db" under [mysql] in
Streamlit Secrets. Keep credentials out of the repository.
"""
import sqlite3
from contextlib import closing

import streamlit as st


# The full MySQL script is available inside the app for the classroom demo.
SQL = """CREATE DATABASE college_db;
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
    S_Rno INT PRIMARY KEY,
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
(1005, 'Ananya Singh', 'G8', 'Urban Estate', 'Female', 'Patiala');

-- DISPLAY ALL TABLES
SELECT * FROM tb_dept;
SELECT * FROM tb_faculty;
SELECT * FROM tb_subject;
SELECT * FROM tb_students;

-- FETCH G7 STUDENTS
SELECT * FROM tb_students
WHERE S_Class = 'G7';"""


def demo_database():
    # SQLite uses the open connection in place of CREATE DATABASE and USE.
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    setup = SQL.split("USE college_db;", 1)[1].split("-- DISPLAY ALL TABLES", 1)[0]
    db.executescript(setup)
    return db


def connect():
    try:
        settings = st.secrets.to_dict().get("mysql")
    except FileNotFoundError:
        settings = None
    if settings is None:
        return demo_database(), "SQLite demo"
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


def render(db, source):
    students, _ = select_rows(db, "tb_students")
    departments, _ = select_rows(db, "tb_dept")
    faculty, _ = select_rows(db, "tb_faculty")
    subjects, _ = select_rows(db, "tb_subject")
    dept_names = {r["D_ID"]: r["D_Name"] for r in departments}

    st.title("College records")
    st.caption(f"college_db  ·  {source}")
    tabs = st.tabs(["Students", "Departments", "Faculty", "Subjects"])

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
        a, b = st.columns(2)
        with a:
            dept = dropdown("Department", list(dept_names), "dept", "All departments", dept_names)
        with b:
            # The supplied tables contain no department-head assignment.
            # Let the user choose one for this session without changing the schema.
            candidates = {r["F_ID"]: r["F_Name"] for r in faculty if r["F_Dept"] == dept}
            saved = st.session_state.setdefault("head_choices", {})
            options = [None, *candidates]
            previous = saved.get(dept)
            picked = st.selectbox(
                "Department head", options, key=f"head_{dept}",
                index=options.index(previous) if previous in options else 0,
                format_func=lambda fid: candidates.get(fid, "Select a teacher"),
                disabled=dept is None or not candidates,
            )
            if dept is not None:
                saved[dept] = picked
        st.caption("Choose a department to select its head. This choice applies only to this session.")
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

    with st.expander("Original MySQL script"):
        st.code(SQL, language="sql")


def main():
    st.set_page_config(page_title="College records", page_icon="🎓", layout="wide")
    st.markdown("""<style>
    .block-container {max-width:1140px; padding-top:3.5rem; padding-bottom:2rem}
    [data-testid="stHeadingWithActionElements"] h1 {letter-spacing:-.035em}
    [data-baseweb="tab-list"] {gap:1.5rem}
    [data-baseweb="tab-panel"] {padding-top:1.4rem}
    [data-testid="stDataFrame"] {margin-bottom:.3rem}
    </style>""", unsafe_allow_html=True)
    try:
        db, source = connect()
    except Exception as error:
        st.error(f"Could not open college_db ({type(error).__name__}). Check the MySQL settings in Secrets.")
        return
    with closing(db):
        try:
            render(db, source)
        except Exception as error:
            if type(error).__module__.startswith(("mysql.", "sqlite3")):
                st.error("Check that college_db contains the four tables from the supplied SQL.")
            else:
                raise


if __name__ == "__main__":
    main()
