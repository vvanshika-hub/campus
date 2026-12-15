"""Run with: python -m streamlit run app.py

The default demo uses the supplied SQL in memory. No external files are needed.
To read an existing MySQL database, run the SQL in Workbench first and add
host, port, user, password and database = "college_db" under [mysql] in
Streamlit Secrets. Keep credentials out of the repository.
"""
import sqlite3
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
(1005, 'Ananya Singh', 'G8', 'Urban Estate', 'Female', 'Patiala');"""

FACT_DDL = """-- FACT 1: one group membership per student per semester.
CREATE TABLE tb_fact1 (
    Semester INT NOT NULL CHECK (Semester BETWEEN 1 AND 8),
    S_Class VARCHAR(20) NOT NULL,
    S_Rno INT NOT NULL,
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

SQL = "\n\n".join((MASTER_SQL, FACT_DDL, SAMPLE_SQL, REPORT_SQL))


def demo_database():
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(MASTER_SQL.split("USE college_db;", 1)[1])
    db.executescript(FACT_DDL)
    db.executescript(SAMPLE_SQL)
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


def render(db, source):
    students, _ = select_rows(db, "tb_students")
    departments, _ = select_rows(db, "tb_dept")
    faculty, _ = select_rows(db, "tb_faculty")
    subjects, _ = select_rows(db, "tb_subject")
    dept_names = {r["D_ID"]: r["D_Name"] for r in departments}

    st.title("College records")
    if source == "SQLite demo":
        st.caption("college_db  ·  SQLite demo  ·  Sample groups and teaching assignments for semesters 1–8")
    else:
        st.caption("college_db  ·  MySQL")

    ready = True
    if source == "MySQL":
        try:
            for table in FACTS.values():
                fetch(db, f"SELECT 1 FROM {table} LIMIT 1")
        except Exception as error:
            if getattr(error, "errno", None) != 1146:
                raise
            ready = False
            st.warning("The two fact tables are missing. For the original four-table classroom "
                       "database, run the upgrade script in Workbench once, then reload.")
            with st.expander("MySQL upgrade for the four original master tables"):
                st.code("USE college_db;\n" + FACT_DDL + "\n" + SAMPLE_SQL, language="sql")

    first, second, *tabs = st.tabs([
        "Fact 1 · Student List", "Fact 2 · Subject Allocation",
        "Students", "Departments", "Faculty", "Subjects"
    ])
    if ready:
        with first:
            student_list(db)
        with second:
            subject_allocation(db)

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


    with st.expander("Complete MySQL script · 4 master tables and 2 fact tables"):
        st.caption("For a new college_db database. The additional subject and allocation rows are sample data.")
        st.download_button("Download SQL", SQL, file_name="college_db.sql", mime="text/plain")
        st.code(SQL, language="sql")


def main():
    st.set_page_config(page_title="College records", page_icon="🎓", layout="wide")
    st.markdown("""<style>
    .block-container {max-width:1220px; padding-top:3.5rem; padding-bottom:2rem}
    [data-testid="stHeadingWithActionElements"] h1 {letter-spacing:-.035em}
    [data-baseweb="tab-list"] {gap:1.5rem}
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
            render(db, source)
        except Exception as error:
            if type(error).__module__.startswith(("mysql.", "sqlite3")):
                st.error("Check the tables and columns in college_db against the classroom SQL.")
            else:
                raise


if __name__ == "__main__":
    main()
