#!/usr/bin/env python3
"""
course_mgmt_ui.py

Tkinter UI for CourseManagement database (students, alumni, placements, internships, etc.)

Default: SQLite backend for easy run. Switch to MySQL by setting DB_BACKEND = "mysql"
and editing MYSQL_CONFIG.

Run:
    python course_mgmt_ui.py
"""

import os
import csv
import sqlite3
import datetime
import pymysql
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

# =====================
# DATABASE CONFIG
# =====================

# ==== CONFIG ====
DB_BACKEND = "mysql"
MYSQL_CONFIG = {
    "host": "127.0.0.1",        # or "localhost" — both worked for you
    "user": "root",
    "password": "Bhav@5325",
    "db": "CourseManagement",
    "port": 3306,
    "charset": "utf8mb4",
}

# FIX 7: Connection Pooling for Production
# Uncomment below to use connection pooling (requires: pip install DBUtils)
# from DBUtils.PooledDB import PooledDB
# DB_POOL = PooledDB(
#     creator=pymysql,
#     maxconnections=6,
#     mincached=2,
#     maxcached=5,
#     blocking=True,
#     **MYSQL_CONFIG
# )


# ========================================================================
# DB Layer (abstracts sqlite and mysql)
# ========================================================================
class DB:
    def __init__(self):
        self.backend = DB_BACKEND
        self.conn = None
        if self.backend == "sqlite":
            self.conn = sqlite3.connect(SQLITE_DB_FILE, detect_types=sqlite3.PARSE_DECLTYPES|sqlite3.PARSE_COLNAMES)
            self.conn.row_factory = sqlite3.Row
        elif self.backend == "mysql":
            try:
                import pymysql
            except Exception as e:
                raise RuntimeError("pymysql required for MySQL backend: pip install pymysql") from e
            # set cursorclass to DictCursor-like if available
            MYSQL_CONFIG["cursorclass"] = pymysql.cursors.DictCursor
            self._pymysql = pymysql
            self.conn = pymysql.connect(**MYSQL_CONFIG)
        else:
            raise RuntimeError("Unsupported DB_BACKEND: " + str(self.backend))

    def cursor(self):
        return self.conn.cursor()

    def execute(self, sql, params=()):
        cur = self.cursor()
        try:
            cur.execute(sql, params)
            # For sqlite, commit below
            return cur
        except Exception:
            cur.close()
            raise

    def executemany(self, sql, seq):
        cur = self.cursor()
        try:
            cur.executemany(sql, seq)
            return cur
        except Exception:
            cur.close()
            raise

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.close()

    def query_all(self, sql, params=()):
        cur = self.execute(sql, params)
        rows = cur.fetchall()
        cur.close()
        # convert sqlite Row to dict-like
        if self.backend == "sqlite":
            return [dict(r) for r in rows]
        else:
            return rows

    def query_one(self, sql, params=()):
        cur = self.execute(sql, params)
        row = cur.fetchone()
        cur.close()
        if self.backend == "sqlite" and row is not None:
            return dict(row)
        return row

# ========================================================================
# Schema creation (for SQLite) - mirrors your final SQL
# ========================================================================
def init_sqlite_schema(db: DB):
    """Create tables if using sqlite backend"""
    # create tables in safe order
    statements = [
        # Department
        """
        CREATE TABLE IF NOT EXISTS Department (
            Department_ID INTEGER PRIMARY KEY,
            Dept_Name TEXT NOT NULL,
            Location TEXT,
            HOD_Name TEXT
        );
        """,
        # Student
        """
        CREATE TABLE IF NOT EXISTS Student (
            Student_ID INTEGER PRIMARY KEY,
            Name TEXT NOT NULL,
            Email TEXT UNIQUE,
            Phone TEXT,
            DOB DATE,
            Year_of_Study INTEGER,
            Department_ID INTEGER,
            FOREIGN KEY(Department_ID) REFERENCES Department(Department_ID) ON DELETE SET NULL
        );
        """,
        # Instructor
        """
        CREATE TABLE IF NOT EXISTS Instructor (
            Instructor_ID INTEGER PRIMARY KEY,
            Name TEXT NOT NULL,
            Email TEXT UNIQUE,
            Phone TEXT,
            DOJ DATE,
            Qualification TEXT,
            Department_ID INTEGER,
            No_of_Courses_Taught INTEGER DEFAULT 0,
            FOREIGN KEY(Department_ID) REFERENCES Department(Department_ID) ON DELETE SET NULL
        );
        """,
        # Course
        """
        CREATE TABLE IF NOT EXISTS Course (
            Course_ID INTEGER PRIMARY KEY,
            Course_Name TEXT NOT NULL,
            Credits INTEGER,
            Course_Level TEXT,
            No_of_Students_Enrolled INTEGER DEFAULT 0,
            Department_ID INTEGER,
            FOREIGN KEY(Department_ID) REFERENCES Department(Department_ID) ON DELETE SET NULL
        );
        """,
        # Classroom
        """
        CREATE TABLE IF NOT EXISTS Classroom (
            Room_ID INTEGER PRIMARY KEY,
            Location TEXT,
            Capacity INTEGER,
            Course_ID INTEGER,
            FOREIGN KEY(Course_ID) REFERENCES Course(Course_ID) ON DELETE CASCADE
        );
        """,
        # Enrollment
        """
        CREATE TABLE IF NOT EXISTS Enrollment (
            Enrollment_ID INTEGER PRIMARY KEY,
            Student_ID INTEGER,
            Course_ID INTEGER,
            Semester TEXT,
            Grade TEXT,
            FOREIGN KEY(Student_ID) REFERENCES Student(Student_ID) ON DELETE CASCADE,
            FOREIGN KEY(Course_ID) REFERENCES Course(Course_ID) ON DELETE CASCADE
        );
        """,
        # Teaches
        """
        CREATE TABLE IF NOT EXISTS Teaches (
            Teach_ID INTEGER PRIMARY KEY,
            Instructor_ID INTEGER,
            Course_ID INTEGER,
            Semester TEXT,
            Academic_Year TEXT,
            FOREIGN KEY(Instructor_ID) REFERENCES Instructor(Instructor_ID) ON DELETE CASCADE,
            FOREIGN KEY(Course_ID) REFERENCES Course(Course_ID) ON DELETE CASCADE
        );
        """,
        # Alumni
        """
        CREATE TABLE IF NOT EXISTS Alumni (
            Alumni_ID INTEGER PRIMARY KEY AUTOINCREMENT,
            Name TEXT NOT NULL,
            Email TEXT UNIQUE,
            Phone TEXT,
            DOB DATE,
            Graduation_Year INTEGER,
            CGPA REAL,
            Department_ID INTEGER,
            Notes TEXT,
            FOREIGN KEY(Department_ID) REFERENCES Department(Department_ID) ON DELETE SET NULL
        );
        """,
        # Placement
        """
        CREATE TABLE IF NOT EXISTS Placement (
            Placement_ID INTEGER PRIMARY KEY AUTOINCREMENT,
            Student_ID INTEGER,
            Alumni_ID INTEGER,
            Company TEXT NOT NULL,
            Role TEXT,
            Package TEXT,
            Offer_Date DATE,
            On_Campus INTEGER DEFAULT 0,
            Location TEXT,
            Remarks TEXT,
            FOREIGN KEY(Student_ID) REFERENCES Student(Student_ID) ON DELETE SET NULL,
            FOREIGN KEY(Alumni_ID) REFERENCES Alumni(Alumni_ID) ON DELETE SET NULL
        );
        """,
        # Internship
        """
        CREATE TABLE IF NOT EXISTS Internship (
            Internship_ID INTEGER PRIMARY KEY AUTOINCREMENT,
            Student_ID INTEGER,
            Alumni_ID INTEGER,
            Company TEXT NOT NULL,
            Role TEXT,
            Duration TEXT,
            Stipend TEXT,
            Start_Date DATE,
            End_Date DATE,
            Mode TEXT,
            Remarks TEXT,
            FOREIGN KEY(Student_ID) REFERENCES Student(Student_ID) ON DELETE SET NULL,
            FOREIGN KEY(Alumni_ID) REFERENCES Alumni(Alumni_ID) ON DELETE SET NULL
        );
        """,
        # Placement_Help
        """
        CREATE TABLE IF NOT EXISTS Placement_Help (
            Help_ID INTEGER PRIMARY KEY AUTOINCREMENT,
            Title TEXT,
            Description TEXT,
            Link TEXT,
            Created_On DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """,
        # Internship_Help
        """
        CREATE TABLE IF NOT EXISTS Internship_Help (
            Help_ID INTEGER PRIMARY KEY AUTOINCREMENT,
            Title TEXT,
            Description TEXT,
            Link TEXT,
            Created_On DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """,
    ]
    cur = db.cursor()
    try:
        for s in statements:
            cur.execute(s)
        db.commit()
    finally:
        cur.close()

    # Insert some seed data only if empty (safe)
    existing = db.query_one("SELECT COUNT(*) as c FROM Department")
    if existing and existing["c"] == 0:
        seed_departments = [
            (1, 'Computer Science & Engineering', 'Block A', 'Dr. R. S. Menon'),
            (2, 'Electronics & Communication', 'Block B', 'Dr. A. K. Pillai'),
            (3, 'Mechanical Engineering', 'Block C', 'Dr. S. Venkatesh'),
            (4, 'Civil Engineering', 'Block D', 'Dr. N. Chatterjee'),
        ]
        db.executemany("INSERT INTO Department (Department_ID, Dept_Name, Location, HOD_Name) VALUES (?, ?, ?, ?)", seed_departments)
        db.commit()

# ========================================================================
# Utility helpers
# ========================================================================
def to_int(v, default=None):
    try:
        return int(v)
    except Exception:
        return default

def date_or_none(s):
    if not s:
        return None
    try:
        return datetime.date.fromisoformat(s)
    except Exception:
        return None

# export list-of-dicts to CSV
def export_to_csv(rows, columns, filename):
    if not rows:
        raise ValueError("No rows to export")
    with open(filename, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(columns)
        for r in rows:
            w.writerow([r.get(c, "") for c in columns])

# ========================================================================
# Tkinter App
# ========================================================================
class CourseMgmtApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Course Management — Placements & Internships UI")
        self.geometry("1100x700")
        self.minsize(900, 600)

        # DB connection
        try:
            self.db = DB()
        except Exception as e:
            messagebox.showerror("DB error", f"Could not open DB: {e}")
            raise

        if DB_BACKEND == "sqlite":
            init_sqlite_schema(self.db)
        else:
            # FIX 6: Sync enrollment counts at startup for MySQL
            self._sync_enrollment_counts()

        # Build UI
        self._build_main()

    def _sync_enrollment_counts(self):
        """Recalculate Course.No_of_Students_Enrolled from actual Enrollment records"""
        try:
            self.db.execute("""
                UPDATE Course c 
                SET No_of_Students_Enrolled = (
                    SELECT COUNT(*) 
                    FROM Enrollment e 
                    WHERE e.Course_ID = c.Course_ID
                )
            """)
            self.db.commit()
            print("✅ Enrollment counts synchronized")
        except Exception as e:
            print(f"⚠️ Could not sync enrollment counts: {e}")

    def _build_main(self):
        top = ttk.Frame(self)
        top.pack(side="top", fill="x")

        ttk.Label(top, text="Course Management UI", font=("Segoe UI", 16, "bold")).pack(side="left", padx=12, pady=8)
        ttk.Button(top, text="Export Table CSV", command=self._export_current).pack(side="right", padx=6)
        ttk.Button(top, text="Refresh", command=self.refresh_all).pack(side="right", padx=6)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=8)

        # Tabs
        self.tabs = {}
        self._create_tab("Dashboard", self._build_dashboard_tab)
        self._create_tab("Students", self._build_students_tab)
        self._create_tab("Alumni", self._build_alumni_tab)
        self._create_tab("Instructors", self._build_instructors_tab)
        self._create_tab("Courses", self._build_courses_tab)
        self._create_tab("Enrollment", self._build_enrollment_tab)  # FIX 4: New tab
        self._create_tab("Placements", self._build_placements_tab)
        self._create_tab("Internships", self._build_internships_tab)
        self._create_tab("Help & Resources", self._build_help_tab)
        self._create_tab("Reports", self._build_reports_tab)

    def _create_tab(self, title, builder):
        frame = ttk.Frame(self.nb)
        self.nb.add(frame, text=title)
        self.tabs[title] = frame
        builder(frame)

    def refresh_all(self):
        for name in ("Students", "Alumni", "Instructors", "Courses", "Enrollment", "Placements", "Internships", "Help & Resources", "Reports"):
            # call specific refresh functions if exist
            fn = getattr(self, f"refresh_{name.lower().replace(' & ', '_').replace(' ', '_')}", None)
            if callable(fn):
                try:
                    fn()
                except Exception as e:
                    print(f"Refresh {name} failed:", e)

    # -----------------------
    # Dashboard
    # -----------------------
    def _build_dashboard_tab(self, frame):
        f = frame
        ttk.Label(f, text="Overview", font=("Segoe UI", 14)).pack(anchor="w", padx=10, pady=6)
        stats_frame = ttk.Frame(f)
        stats_frame.pack(fill="x", padx=10, pady=6)
        # small stat labels
        self.stat_vars = {}
        for i, (label, query) in enumerate([
            ("Total Students", "SELECT COUNT(*) as c FROM Student"),
            ("Total Alumni", "SELECT COUNT(*) as c FROM Alumni"),
            ("Total Instructors", "SELECT COUNT(*) as c FROM Instructor"),
            ("Total Courses", "SELECT COUNT(*) as c FROM Course"),
            ("Total Placements", "SELECT COUNT(*) as c FROM Placement"),
            ("Total Internships", "SELECT COUNT(*) as c FROM Internship"),
        ]):
            var = tk.StringVar(value="...")
            self.stat_vars[label] = var
            box = ttk.Label(stats_frame, textvariable=var, relief="ridge", padding=8, width=18, anchor="center")
            box.grid(row=0, column=i, padx=6, sticky="nsew")
        ttk.Button(f, text="Refresh Stats", command=self._refresh_stats).pack(anchor="w", padx=10, pady=8)
        self._refresh_stats()

    def _refresh_stats(self):
        for label, q in [
            ("Total Students", "SELECT COUNT(*) as c FROM Student"),
            ("Total Alumni", "SELECT COUNT(*) as c FROM Alumni"),
            ("Total Instructors", "SELECT COUNT(*) as c FROM Instructor"),
            ("Total Courses", "SELECT COUNT(*) as c FROM Course"),
            ("Total Placements", "SELECT COUNT(*) as c FROM Placement"),
            ("Total Internships", "SELECT COUNT(*) as c FROM Internship"),
        ]:
            try:
                row = self.db.query_one(q)
                v = row["c"] if row else 0
            except Exception:
                v = "?"
            self.stat_vars[label].set(f"{label}: {v}")

    # -----------------------
    # STUDENTS TAB
    # -----------------------
    def _build_students_tab(self, frame):
        f = frame
        top = ttk.Frame(f)
        top.pack(fill="x", pady=6, padx=6)
        ttk.Label(top, text="Students", font=("Segoe UI", 12)).pack(side="left")
        search_frame = ttk.Frame(top)
        search_frame.pack(side="right")
        ttk.Label(search_frame, text="Search:").pack(side="left")
        self.student_search_var = tk.StringVar()
        e = ttk.Entry(search_frame, textvariable=self.student_search_var, width=30)
        e.pack(side="left", padx=6)
        ttk.Button(search_frame, text="Go", command=self.refresh_students).pack(side="left")
        ttk.Button(search_frame, text="Add Student", command=self.add_student_dialog).pack(side="left", padx=6)

        cols = ("Student_ID", "Name", "Email", "Phone", "Year_of_Study", "Department_ID")
        tree = ttk.Treeview(f, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=120, anchor="w")
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        tree.bind("<Double-1>", lambda e: self.edit_student_dialog())
        self.students_tree = tree

        bottom = ttk.Frame(f)
        bottom.pack(fill="x", padx=6, pady=6)
        ttk.Button(bottom, text="Edit Selected", command=self.edit_student_dialog).pack(side="left")
        ttk.Button(bottom, text="Delete Selected", command=self.delete_student).pack(side="left", padx=6)
        ttk.Button(bottom, text="Export CSV", command=lambda: self.export_table("Student")).pack(side="right")
        self.refresh_students()

    def refresh_students(self):
        qbase = "SELECT Student_ID, Name, Email, Phone, Year_of_Study, Department_ID FROM Student"
        s = self.student_search_var.get().strip()
        if s:
            q = qbase + " WHERE Name LIKE %s OR Email LIKE %s OR Student_ID LIKE %s"
            params = (f"%{s}%", f"%{s}%", f"%{s}%")
        else:
            q = qbase
            params = ()
        rows = self.db.query_all(q, params)
        self.students_tree.delete(*self.students_tree.get_children())
        for r in rows:
            vals = [r.get(c, "") for c in ("Student_ID", "Name", "Email", "Phone", "Year_of_Study", "Department_ID")]
            self.students_tree.insert("", "end", values=vals)

    def add_student_dialog(self):
        dlg = RecordDialog(self, title="Add Student", fields=[
            ("Student_ID","int"),
            ("Name","text"),
            ("Email","text"),
            ("Phone","text"),
            ("DOB (YYYY-MM-DD)","text"),
            ("Year_of_Study","int"),
            ("Department_ID","int"),
        ])
        if dlg.result:
            vals = dlg.result
            
            # FIX 3: Validate Department_ID before INSERT
            dept_id = to_int(vals["Department_ID"])
            if dept_id is None or str(vals["Department_ID"]).strip() == "":
                messagebox.showerror(
                    "Validation Error", 
                    "Department ID is required!\n\n"
                    "Please enter a valid Department ID.\n"
                    "Available departments:\n"
                    "  1 - Computer Science\n"
                    "  2 - Electronics\n"
                    "  3 - Mechanical"
                )
                return
            
            try:
                self.db.execute(
                    "INSERT INTO Student (Student_ID, Name, Email, Phone, DOB, Year_of_Study, Department_ID) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (int(vals["Student_ID"]), vals["Name"], vals["Email"], vals["Phone"], vals.get("DOB (YYYY-MM-DD)"), to_int(vals["Year_of_Study"]), dept_id)
                )
                self.db.commit()
                messagebox.showinfo("OK", "Student added")
                self.refresh_students()
                self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Error adding student", str(e))

    def edit_student_dialog(self):
        sel = self.students_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a student to edit")
            return
        item = self.students_tree.item(sel[0])["values"]
        sid = item[0]
        row = self.db.query_one("SELECT * FROM Student WHERE Student_ID = %s", (sid,))
        if not row:
            messagebox.showerror("Not found", "Student not found")
            self.refresh_students(); return
        dlg = RecordDialog(self, title="Edit Student", fields=[
            ("Student_ID","int", str(row["Student_ID"])),
            ("Name","text", row["Name"]),
            ("Email","text", row["Email"]),
            ("Phone","text", row["Phone"]),
            ("DOB (YYYY-MM-DD)","text", row.get("DOB") or ""),
            ("Year_of_Study","int", str(row.get("Year_of_Study") or "")),
            ("Department_ID","int", str(row.get("Department_ID") or "")),
        ], readonly_fields=["Student_ID"])
        if dlg.result:
            vals = dlg.result
            try:
                self.db.execute(
                    "UPDATE Student SET Name=%s, Email=%s, Phone=%s, DOB=%s, Year_of_Study=%s, Department_ID=%s WHERE Student_ID = %s",
                    (vals["Name"], vals["Email"], vals["Phone"], vals.get("DOB (YYYY-MM-DD)"), to_int(vals["Year_of_Study"]), to_int(vals["Department_ID"]), int(vals["Student_ID"]))
                )
                self.db.commit()
                messagebox.showinfo("OK", "Student updated")
                self.refresh_students()
            except Exception as e:
                messagebox.showerror("Error updating student", str(e))

    def delete_student(self):
        sel = self.students_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a student to delete")
            return
        sid = self.students_tree.item(sel[0])["values"][0]
        if messagebox.askyesno("Confirm", f"Delete student {sid}? This will cascade delete enrollments."):
            try:
                self.db.execute("DELETE FROM Student WHERE Student_ID = %s", (sid,))
                self.db.commit()
                self.refresh_students(); self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Delete failed", str(e))

    # -----------------------
    # ALUMNI TAB (similar pattern)
    # -----------------------
    def _build_alumni_tab(self, frame):
        f = frame
        top = ttk.Frame(f)
        top.pack(fill="x", pady=6, padx=6)
        ttk.Label(top, text="Alumni (Previous Students)", font=("Segoe UI", 12)).pack(side="left")
        ttk.Button(top, text="Add Alumni", command=self.add_alumni_dialog).pack(side="right")
        ttk.Button(top, text="Export CSV", command=lambda: self.export_table("Alumni")).pack(side="right", padx=6)

        cols = ("Alumni_ID","Name","Email","Phone","Graduation_Year","CGPA","Department_ID")
        tree = ttk.Treeview(f, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=120)
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        tree.bind("<Double-1>", lambda e: self.edit_alumni_dialog())
        self.alumni_tree = tree
        
        bottom = ttk.Frame(f)
        bottom.pack(fill="x", padx=6, pady=6)
        ttk.Button(bottom, text="Edit Selected", command=self.edit_alumni_dialog).pack(side="left")
        ttk.Button(bottom, text="Delete Selected", command=self.delete_alumni).pack(side="left", padx=6)
        
        self.refresh_alumni()

    def refresh_alumni(self):
        rows = self.db.query_all("SELECT Alumni_ID, Name, Email, Phone, Graduation_Year, CGPA, Department_ID FROM Alumni")
        self.alumni_tree.delete(*self.alumni_tree.get_children())
        for r in rows:
            self.alumni_tree.insert("", "end", values=[r.get(c,"") for c in ("Alumni_ID","Name","Email","Phone","Graduation_Year","CGPA","Department_ID")])

    def add_alumni_dialog(self):
        dlg = RecordDialog(self, title="Add Alumni", fields=[
            ("Name","text"),
            ("Email","text"),
            ("Phone","text"),
            ("DOB (YYYY-MM-DD)","text"),
            ("Graduation_Year","int"),
            ("CGPA","text"),
            ("Department_ID","int"),
            ("Notes","text"),
        ])
        if dlg.result:
            vals = dlg.result
            try:
                self.db.execute("INSERT INTO Alumni (Name, Email, Phone, DOB, Graduation_Year, CGPA, Department_ID, Notes) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                                (vals["Name"], vals["Email"], vals["Phone"], vals.get("DOB (YYYY-MM-DD)"), to_int(vals["Graduation_Year"]), float(vals["CGPA"]) if vals.get("CGPA") else None, to_int(vals["Department_ID"]), vals.get("Notes")))
                self.db.commit()
                messagebox.showinfo("OK","Alumni added")
                self.refresh_alumni(); self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Error adding alumni", str(e))

    def edit_alumni_dialog(self):
        sel = self.alumni_tree.selection()
        if not sel:
            messagebox.showwarning("Select","Select an alumni to edit")
            return
        aid = self.alumni_tree.item(sel[0])["values"][0]
        row = self.db.query_one("SELECT * FROM Alumni WHERE Alumni_ID = %s", (aid,))
        if not row:
            messagebox.showerror("Not found","Alumni not found"); return
        dlg = RecordDialog(self, title="Edit Alumni", fields=[
            ("Alumni_ID","int", str(row["Alumni_ID"])),
            ("Name","text", row["Name"]),
            ("Email","text", row["Email"]),
            ("Phone","text", row["Phone"]),
            ("DOB (YYYY-MM-DD)","text", row.get("DOB") or ""),
            ("Graduation_Year","int", str(row.get("Graduation_Year") or "")),
            ("CGPA","text", str(row.get("CGPA") or "")),
            ("Department_ID","int", str(row.get("Department_ID") or "")),
            ("Notes","text", row.get("Notes") or ""),
        ], readonly_fields=["Alumni_ID"])
        if dlg.result:
            vals = dlg.result
            try:
                self.db.execute("UPDATE Alumni SET Name=%s, Email=%s, Phone=%s, DOB=%s, Graduation_Year=%s, CGPA=%s, Department_ID=%s, Notes=%s WHERE Alumni_ID=%s",
                                (vals["Name"], vals["Email"], vals["Phone"], vals.get("DOB (YYYY-MM-DD)"), to_int(vals["Graduation_Year"]), float(vals["CGPA"]) if vals.get("CGPA") else None, to_int(vals["Department_ID"]), vals.get("Notes"), int(vals["Alumni_ID"])))
                self.db.commit()
                messagebox.showinfo("OK","Alumni updated"); self.refresh_alumni()
            except Exception as e:
                messagebox.showerror("Error updating alumni", str(e))
    
    def delete_alumni(self):
        sel = self.alumni_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select an alumni to delete")
            return
        aid = self.alumni_tree.item(sel[0])["values"][0]
        name = self.alumni_tree.item(sel[0])["values"][1]
        if messagebox.askyesno("Confirm", f"Delete alumni {name} (ID: {aid})?\n\nThis may affect placement/internship records."):
            try:
                self.db.execute("DELETE FROM Alumni WHERE Alumni_ID = %s", (aid,))
                self.db.commit()
                messagebox.showinfo("Success", "Alumni deleted successfully")
                self.refresh_alumni(); self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Delete failed", str(e))

    # -----------------------
    # INSTRUCTORS TAB
    # -----------------------
    def _build_instructors_tab(self, frame):
        f = frame
        top = ttk.Frame(f); top.pack(fill="x", pady=6, padx=6)
        ttk.Label(top, text="Instructors", font=("Segoe UI",12)).pack(side="left")
        ttk.Button(top, text="Add Instructor", command=self.add_instructor_dialog).pack(side="right")
        ttk.Button(top, text="Export CSV", command=lambda: self.export_table("Instructor")).pack(side="right", padx=6)

        cols = ("Instructor_ID","Name","Email","Phone","DOJ","Qualification","Department_ID","No_of_Courses_Taught")
        tree = ttk.Treeview(f, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=120)
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        tree.bind("<Double-1>", lambda e: self.edit_instructor_dialog())
        self.instructors_tree = tree
        
        bottom = ttk.Frame(f)
        bottom.pack(fill="x", padx=6, pady=6)
        ttk.Button(bottom, text="Edit Selected", command=self.edit_instructor_dialog).pack(side="left")
        ttk.Button(bottom, text="Delete Selected", command=self.delete_instructor).pack(side="left", padx=6)
        
        self.refresh_instructors()

    def refresh_instructors(self):
        rows = self.db.query_all("SELECT Instructor_ID, Name, Email, Phone, DOJ, Qualification, Department_ID, No_of_Courses_Taught FROM Instructor")
        self.instructors_tree.delete(*self.instructors_tree.get_children())
        for r in rows:
            self.instructors_tree.insert("", "end", values=[r.get(c,"") for c in ("Instructor_ID","Name","Email","Phone","DOJ","Qualification","Department_ID","No_of_Courses_Taught")])

    def add_instructor_dialog(self):
        dlg = RecordDialog(self, title="Add Instructor", fields=[
            ("Instructor_ID","int"),
            ("Name","text"),
            ("Email","text"),
            ("Phone","text"),
            ("DOJ (YYYY-MM-DD)","text"),
            ("Qualification","text"),
            ("Department_ID","int"),
            ("No_of_Courses_Taught","int"),
        ])
        if dlg.result:
            vals = dlg.result
            try:
                self.db.execute("INSERT INTO Instructor (Instructor_ID, Name, Email, Phone, DOJ, Qualification, Department_ID, No_of_Courses_Taught) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                                (to_int(vals["Instructor_ID"]), vals["Name"], vals["Email"], vals["Phone"], vals.get("DOJ (YYYY-MM-DD)"), vals["Qualification"], to_int(vals["Department_ID"]), to_int(vals.get("No_of_Courses_Taught"))))
                self.db.commit()
                messagebox.showinfo("OK","Instructor added"); self.refresh_instructors(); self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Error adding instructor", str(e))

    def edit_instructor_dialog(self):
        sel = self.instructors_tree.selection()
        if not sel:
            messagebox.showwarning("Select","Select an instructor to edit"); return
        iid = self.instructors_tree.item(sel[0])["values"][0]
        row = self.db.query_one("SELECT * FROM Instructor WHERE Instructor_ID = %s", (iid,))
        if not row:
            messagebox.showerror("Not found","Instructor not found"); return
        dlg = RecordDialog(self, title="Edit Instructor", fields=[
            ("Instructor_ID","int", str(row["Instructor_ID"])),
            ("Name","text", row["Name"]),
            ("Email","text", row["Email"]),
            ("Phone","text", row["Phone"]),
            ("DOJ (YYYY-MM-DD)","text", row.get("DOJ") or ""),
            ("Qualification","text", row.get("Qualification") or ""),
            ("Department_ID","int", str(row.get("Department_ID") or "")),
            ("No_of_Courses_Taught","int", str(row.get("No_of_Courses_Taught") or "0")),
        ], readonly_fields=["Instructor_ID"])
        if dlg.result:
            vals = dlg.result
            try:
                self.db.execute("UPDATE Instructor SET Name=%s, Email=%s, Phone=%s, DOJ=%s, Qualification=%s, Department_ID=%s, No_of_Courses_Taught=%s WHERE Instructor_ID=%s",
                                (vals["Name"], vals["Email"], vals["Phone"], vals.get("DOJ (YYYY-MM-DD)"), vals.get("Qualification"), to_int(vals["Department_ID"]), to_int(vals.get("No_of_Courses_Taught")), int(vals["Instructor_ID"])))
                self.db.commit(); messagebox.showinfo("OK","Instructor updated"); self.refresh_instructors()
            except Exception as e:
                messagebox.showerror("Error updating instructor", str(e))
    
    def delete_instructor(self):
        sel = self.instructors_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select an instructor to delete")
            return
        iid = self.instructors_tree.item(sel[0])["values"][0]
        name = self.instructors_tree.item(sel[0])["values"][1]
        if messagebox.askyesno("Confirm", f"Delete instructor {name} (ID: {iid})?\n\nThis will cascade delete teaching assignments."):
            try:
                self.db.execute("DELETE FROM Instructor WHERE Instructor_ID = %s", (iid,))
                self.db.commit()
                messagebox.showinfo("Success", "Instructor deleted successfully")
                self.refresh_instructors(); self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Delete failed", str(e))

    # -----------------------
    # COURSES TAB
    # -----------------------
    def _build_courses_tab(self, frame):
        f = frame
        top = ttk.Frame(f); top.pack(fill="x", padx=6, pady=6)
        ttk.Label(top, text="Courses", font=("Segoe UI",12)).pack(side="left")
        ttk.Button(top, text="Add Course", command=self.add_course_dialog).pack(side="right")
        ttk.Button(top, text="Export CSV", command=lambda: self.export_table("Course")).pack(side="right", padx=6)

        cols = ("Course_ID","Course_Name","Credits","Course_Level","No_of_Students_Enrolled","Department_ID")
        tree = ttk.Treeview(f, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=140)
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        tree.bind("<Double-1>", lambda e: self.edit_course_dialog())
        self.courses_tree = tree
        
        bottom = ttk.Frame(f)
        bottom.pack(fill="x", padx=6, pady=6)
        ttk.Button(bottom, text="Edit Selected", command=self.edit_course_dialog).pack(side="left")
        ttk.Button(bottom, text="Delete Selected", command=self.delete_course).pack(side="left", padx=6)
        
        self.refresh_courses()

    def refresh_courses(self):
        rows = self.db.query_all("SELECT Course_ID, Course_Name, Credits, Course_Level, No_of_Students_Enrolled, Department_ID FROM Course")
        self.courses_tree.delete(*self.courses_tree.get_children())
        for r in rows:
            self.courses_tree.insert("", "end", values=[r.get(c,"") for c in ("Course_ID","Course_Name","Credits","Course_Level","No_of_Students_Enrolled","Department_ID")])

    def add_course_dialog(self):
        dlg = RecordDialog(self, title="Add Course", fields=[
            ("Course_ID","int"),
            ("Course_Name","text"),
            ("Credits","int"),
            ("Course_Level","text"),
            ("Department_ID","int")
        ])
        if dlg.result:
            v = dlg.result
            try:
                self.db.execute("INSERT INTO Course (Course_ID, Course_Name, Credits, Course_Level, Department_ID) VALUES (%s, %s, %s, %s, %s)",
                                (to_int(v["Course_ID"]), v["Course_Name"], to_int(v["Credits"]), v["Course_Level"], to_int(v["Department_ID"])))
                self.db.commit(); messagebox.showinfo("OK","Course added"); self.refresh_courses()
            except Exception as e:
                messagebox.showerror("Error adding course", str(e))

    def edit_course_dialog(self):
        sel = self.courses_tree.selection()
        if not sel:
            messagebox.showwarning("Select","Select a course to edit"); return
        cid = self.courses_tree.item(sel[0])["values"][0]
        row = self.db.query_one("SELECT * FROM Course WHERE Course_ID = %s", (cid,))
        if not row: messagebox.showerror("Not found","Course not found"); return
        dlg = RecordDialog(self, title="Edit Course", fields=[
            ("Course_ID","int", str(row["Course_ID"])),
            ("Course_Name","text", row["Course_Name"]),
            ("Credits","int", str(row.get("Credits") or "")),
            ("Course_Level","text", row.get("Course_Level") or ""),
            ("Department_ID","int", str(row.get("Department_ID") or "")),
        ], readonly_fields=["Course_ID"])
        if dlg.result:
            v = dlg.result
            try:
                self.db.execute("UPDATE Course SET Course_Name=%s, Credits=%s, Course_Level=%s, Department_ID=%s WHERE Course_ID=%s",
                                (v["Course_Name"], to_int(v["Credits"]), v["Course_Level"], to_int(v["Department_ID"]), int(v["Course_ID"])))
                self.db.commit(); messagebox.showinfo("OK","Course updated"); self.refresh_courses()
            except Exception as e:
                messagebox.showerror("Error updating course", str(e))
    
    def delete_course(self):
        sel = self.courses_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a course to delete")
            return
        cid = self.courses_tree.item(sel[0])["values"][0]
        name = self.courses_tree.item(sel[0])["values"][1]
        if messagebox.askyesno("Confirm", f"Delete course {name} (ID: {cid})?\n\nThis will cascade delete enrollments and teaching assignments."):
            try:
                self.db.execute("DELETE FROM Course WHERE Course_ID = %s", (cid,))
                self.db.commit()
                messagebox.showinfo("Success", "Course deleted successfully")
                self.refresh_courses(); self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Delete failed", str(e))

    # -----------------------
    # ENROLLMENT TAB - FIX 4: NEW FEATURE
    # -----------------------
    def _build_enrollment_tab(self, frame):
        f = frame
        
        # Top section - Enroll Student Form
        form_frame = ttk.LabelFrame(f, text="Enroll Student in Course", padding=10)
        form_frame.pack(fill="x", padx=10, pady=10)
        
        # Student dropdown
        ttk.Label(form_frame, text="Select Student:").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.enroll_student_var = tk.StringVar()
        self.enroll_student_combo = ttk.Combobox(form_frame, textvariable=self.enroll_student_var, width=40, state="readonly")
        self.enroll_student_combo.grid(row=0, column=1, padx=5, pady=5)
        
        # Course dropdown
        ttk.Label(form_frame, text="Select Course:").grid(row=1, column=0, sticky="w", padx=5, pady=5)
        self.enroll_course_var = tk.StringVar()
        self.enroll_course_combo = ttk.Combobox(form_frame, textvariable=self.enroll_course_var, width=40, state="readonly")
        self.enroll_course_combo.grid(row=1, column=1, padx=5, pady=5)
        
        # Semester
        ttk.Label(form_frame, text="Semester:").grid(row=2, column=0, sticky="w", padx=5, pady=5)
        self.enroll_semester_var = tk.StringVar(value="Sem 4")
        ttk.Entry(form_frame, textvariable=self.enroll_semester_var, width=20).grid(row=2, column=1, sticky="w", padx=5, pady=5)
        
        # Grade
        ttk.Label(form_frame, text="Grade (optional):").grid(row=3, column=0, sticky="w", padx=5, pady=5)
        self.enroll_grade_var = tk.StringVar(value="")
        ttk.Entry(form_frame, textvariable=self.enroll_grade_var, width=20).grid(row=3, column=1, sticky="w", padx=5, pady=5)
        
        # Buttons
        btn_frame = ttk.Frame(form_frame)
        btn_frame.grid(row=4, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text="Enroll Student", command=self.enroll_student_action).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Refresh Lists", command=self.refresh_enrollment_dropdowns).pack(side="left", padx=5)
        
        # Bottom section - Current Enrollments Table
        list_frame = ttk.LabelFrame(f, text="Current Enrollments", padding=10)
        list_frame.pack(fill="both", expand=True, padx=10, pady=(10, 5))
        
        cols = ("Enrollment_ID", "Student_ID", "Student_Name", "Course_ID", "Course_Name", "Semester", "Grade")
        tree = ttk.Treeview(list_frame, columns=cols, show="headings", height=12)
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=120)
        tree.pack(fill="both", expand=True)
        tree.bind("<Double-1>", lambda e: self.edit_enrollment_dialog())
        self.enrollment_tree = tree
        
        # Bottom buttons
        bottom = ttk.Frame(f)
        bottom.pack(fill="x", padx=10, pady=(5, 10))
        ttk.Button(bottom, text="Update Selected", command=self.edit_enrollment_dialog).pack(side="left", padx=5)
        ttk.Button(bottom, text="Delete Selected", command=self.unenroll_student).pack(side="left", padx=5)
        ttk.Button(bottom, text="Refresh", command=self.refresh_enrollment).pack(side="left", padx=5)
        
        # Initial load
        self.refresh_enrollment_dropdowns()
        self.refresh_enrollment()
    
    def refresh_enrollment_dropdowns(self):
        """Populate student and course dropdowns from database"""
        try:
            # Get students
            students = self.db.query_all("SELECT Student_ID, Name FROM Student ORDER BY Name")
            student_options = [f"{s['Student_ID']} - {s['Name']}" for s in students]
            self.enroll_student_combo['values'] = student_options
            if student_options:
                self.enroll_student_combo.current(0)
            
            # Get courses
            courses = self.db.query_all("SELECT Course_ID, Course_Name FROM Course ORDER BY Course_Name")
            course_options = [f"{c['Course_ID']} - {c['Course_Name']}" for c in courses]
            self.enroll_course_combo['values'] = course_options
            if course_options:
                self.enroll_course_combo.current(0)
        except Exception as e:
            messagebox.showerror("Error", f"Could not load dropdowns: {e}")
    
    def refresh_enrollment(self):
        """Refresh enrollment list with JOIN to show names"""
        try:
            query = """
                SELECT 
                    e.Enrollment_ID,
                    e.Student_ID,
                    s.Name as Student_Name,
                    e.Course_ID,
                    c.Course_Name,
                    e.Semester,
                    e.Grade
                FROM Enrollment e
                JOIN Student s ON e.Student_ID = s.Student_ID
                JOIN Course c ON e.Course_ID = c.Course_ID
                ORDER BY e.Enrollment_ID
            """
            rows = self.db.query_all(query)
            self.enrollment_tree.delete(*self.enrollment_tree.get_children())
            for r in rows:
                self.enrollment_tree.insert("", "end", values=[
                    r['Enrollment_ID'],
                    r['Student_ID'],
                    r['Student_Name'],
                    r['Course_ID'],
                    r['Course_Name'],
                    r['Semester'],
                    r.get('Grade', '')
                ])
        except Exception as e:
            messagebox.showerror("Error", f"Could not refresh enrollments: {e}")
    
    def enroll_student_action(self):
        """FIX 4 & 5: Use stored procedure with validation functions (with fallback)"""
        try:
            # Parse selections
            student_str = self.enroll_student_var.get()
            course_str = self.enroll_course_var.get()
            
            if not student_str or not course_str:
                messagebox.showwarning("Input Required", "Please select both student and course")
                return
            
            student_id = int(student_str.split(' - ')[0])
            course_id = int(course_str.split(' - ')[0])
            semester = self.enroll_semester_var.get().strip()
            grade = self.enroll_grade_var.get().strip() or None
            
            if not semester:
                messagebox.showwarning("Input Required", "Please enter a semester (e.g., 'Sem 4')")
                return
            
            # Manual validation: Check if already enrolled
            existing = self.db.query_one(
                "SELECT * FROM Enrollment WHERE Student_ID = %s AND Course_ID = %s",
                (student_id, course_id)
            )
            if existing:
                # Ask if user wants to update the existing enrollment
                if messagebox.askyesno(
                    "Already Enrolled",
                    f"Student is already enrolled in this course!\n\n"
                    f"Current Grade: {existing.get('Grade') or 'None'}\n"
                    f"Current Semester: {existing.get('Semester')}\n\n"
                    f"Do you want to UPDATE the enrollment with new values?\n"
                    f"New Grade: {grade or 'None'}\n"
                    f"New Semester: {semester}"
                ):
                    try:
                        self.db.execute(
                            "UPDATE Enrollment SET Semester = %s, Grade = %s WHERE Student_ID = %s AND Course_ID = %s",
                            (semester, grade, student_id, course_id)
                        )
                        self.db.commit()
                        messagebox.showinfo("Success", "Enrollment updated successfully!")
                        self.refresh_enrollment()
                        self.refresh_courses()
                        self._refresh_stats()
                        return
                    except Exception as update_err:
                        messagebox.showerror("Update Error", f"Could not update enrollment:\n\n{update_err}")
                        return
                else:
                    return
            
            # Try using stored procedure first (best practice with triggers)
            try:
                cur = self.db.cursor()
                cur.execute("CALL EnrollStudent(%s, %s, %s, %s)", (student_id, course_id, semester, grade))
                self.db.commit()
                cur.close()
                
                messagebox.showinfo("Success", "Student enrolled successfully!\n\nUsed stored procedure with trigger.")
                self.refresh_enrollment()
                self.refresh_courses()
                self._refresh_stats()
                return
                
            except Exception as proc_err:
                # Stored procedure failed - check if it's because procedure doesn't exist
                err_msg = str(proc_err).lower()
                if "procedure" in err_msg and "does not exist" in err_msg:
                    print("⚠️ Stored procedure not found, using direct INSERT")
                    # Fall back to direct INSERT
                elif "already enrolled" in err_msg:
                    messagebox.showerror("Duplicate", "Student is already enrolled in this course.")
                    return
                else:
                    # Re-raise if it's a different error
                    print(f"Stored procedure error: {proc_err}")
            
            # Fallback: Direct INSERT (triggers will still fire)
            try:
                # Get the next Enrollment_ID
                max_id_row = self.db.query_one("SELECT COALESCE(MAX(Enrollment_ID), 0) + 1 as next_id FROM Enrollment")
                next_id = max_id_row['next_id'] if max_id_row else 1
                
                self.db.execute(
                    "INSERT INTO Enrollment (Enrollment_ID, Student_ID, Course_ID, Semester, Grade) VALUES (%s, %s, %s, %s, %s)",
                    (next_id, student_id, course_id, semester, grade)
                )
                self.db.commit()
                
                messagebox.showinfo("Success", "Student enrolled successfully!\n\nTriggers auto-updated enrollment count.")
                self.refresh_enrollment()
                self.refresh_courses()
                self._refresh_stats()
                
            except Exception as insert_err:
                raise insert_err
                    
        except Exception as e:
            err_msg = str(e)
            # User-friendly error messages
            if "foreign key" in err_msg.lower():
                messagebox.showerror("Invalid Reference", "Student or Course ID does not exist in database.")
            elif "duplicate" in err_msg.lower():
                messagebox.showerror("Duplicate Entry", "This enrollment already exists.")
            else:
                messagebox.showerror("Enrollment Error", f"Could not enroll student:\n\n{err_msg}")
    
    def unenroll_student(self):
        """Remove selected enrollment"""
        sel = self.enrollment_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select an enrollment to remove")
            return
        
        item = self.enrollment_tree.item(sel[0])["values"]
        enrollment_id = item[0]
        student_name = item[2]
        course_name = item[4]
        
        if messagebox.askyesno("Confirm", f"Unenroll {student_name} from {course_name}?\n\nThis will trigger enrollment count decrement."):
            try:
                self.db.execute("DELETE FROM Enrollment WHERE Enrollment_ID = %s", (enrollment_id,))
                self.db.commit()
                messagebox.showinfo("Success", "Student unenrolled. Trigger decremented course enrollment count.")
                self.refresh_enrollment()
                self.refresh_courses()
                self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Error", f"Could not unenroll student:\n\n{e}")
    
    def edit_enrollment_dialog(self):
        """Update selected enrollment (semester and/or grade)"""
        sel = self.enrollment_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select an enrollment to update")
            return
        
        item = self.enrollment_tree.item(sel[0])["values"]
        enrollment_id = item[0]
        student_id = item[1]
        student_name = item[2]
        course_id = item[3]
        course_name = item[4]
        current_semester = item[5]
        current_grade = item[6]
        
        dlg = RecordDialog(self, title=f"Update Enrollment: {student_name} - {course_name}", fields=[
            ("Enrollment_ID", "int", str(enrollment_id)),
            ("Student", "text", f"{student_id} - {student_name}"),
            ("Course", "text", f"{course_id} - {course_name}"),
            ("Semester", "text", current_semester or ""),
            ("Grade", "text", current_grade or ""),
        ], readonly_fields=["Enrollment_ID", "Student", "Course"])
        
        if dlg.result:
            vals = dlg.result
            new_semester = vals["Semester"].strip()
            new_grade = vals["Grade"].strip() or None
            
            if not new_semester:
                messagebox.showerror("Required", "Semester is required!")
                return
            
            try:
                self.db.execute(
                    "UPDATE Enrollment SET Semester = %s, Grade = %s WHERE Enrollment_ID = %s",
                    (new_semester, new_grade, enrollment_id)
                )
                self.db.commit()
                messagebox.showinfo("Success", "Enrollment updated successfully!")
                self.refresh_enrollment()
            except Exception as e:
                messagebox.showerror("Error", f"Could not update enrollment:\n\n{e}")

    # -----------------------
    # PLACEMENTS TAB
    # -----------------------
    def _build_placements_tab(self, frame):
        f = frame
        top = ttk.Frame(f); top.pack(fill="x", padx=6, pady=6)
        ttk.Label(top, text="Placements", font=("Segoe UI",12)).pack(side="left")
        ttk.Button(top, text="Add Placement", command=self.add_placement_dialog).pack(side="right")
        ttk.Button(top, text="Export CSV", command=lambda: self.export_table("Placement")).pack(side="right", padx=6)

        cols = ("Placement_ID","Student_ID","Alumni_ID","Company","Role","Package","Offer_Date","On_Campus","Location")
        tree = ttk.Treeview(f, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=130)
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        tree.bind("<Double-1>", lambda e: self.edit_placement_dialog())
        self.placements_tree = tree
        
        bottom = ttk.Frame(f)
        bottom.pack(fill="x", padx=6, pady=6)
        ttk.Button(bottom, text="Edit Selected", command=self.edit_placement_dialog).pack(side="left")
        ttk.Button(bottom, text="Delete Selected", command=self.delete_placement).pack(side="left", padx=6)
        
        self.refresh_placements()

    def refresh_placements(self):
        rows = self.db.query_all("SELECT Placement_ID, Student_ID, Alumni_ID, Company, Role, Package, Offer_Date, On_Campus, Location FROM Placement")
        self.placements_tree.delete(*self.placements_tree.get_children())
        for r in rows:
            self.placements_tree.insert("", "end", values=[r.get(c,"") for c in ("Placement_ID","Student_ID","Alumni_ID","Company","Role","Package","Offer_Date","On_Campus","Location")])

    def add_placement_dialog(self):
        # Create a custom dialog with dropdowns
        dialog = tk.Toplevel(self)
        dialog.title("Add Placement")
        dialog.geometry("500x450")
        dialog.transient(self)
        dialog.grab_set()
        
        # Student selection
        ttk.Label(dialog, text="Select Student (optional):").grid(row=0, column=0, sticky="w", padx=10, pady=5)
        student_var = tk.StringVar()
        student_combo = ttk.Combobox(dialog, textvariable=student_var, width=40, state="readonly")
        try:
            students = self.db.query_all("SELECT Student_ID, Name FROM Student ORDER BY Name")
            student_options = ["None (Alumni only)"] + [f"{s['Student_ID']} - {s['Name']}" for s in students]
            student_combo['values'] = student_options
            student_combo.current(0)
        except Exception as e:
            student_combo['values'] = ["None (Alumni only)"]
            student_combo.current(0)
        student_combo.grid(row=0, column=1, padx=10, pady=5)
        
        # Alumni selection
        ttk.Label(dialog, text="Select Alumni (optional):").grid(row=1, column=0, sticky="w", padx=10, pady=5)
        alumni_var = tk.StringVar()
        alumni_combo = ttk.Combobox(dialog, textvariable=alumni_var, width=40, state="readonly")
        try:
            alumni = self.db.query_all("SELECT Alumni_ID, Name FROM Alumni ORDER BY Name")
            alumni_options = ["None (Student only)"] + [f"{a['Alumni_ID']} - {a['Name']}" for a in alumni]
            alumni_combo['values'] = alumni_options
            alumni_combo.current(0)
        except Exception as e:
            alumni_combo['values'] = ["None (Student only)"]
            alumni_combo.current(0)
        alumni_combo.grid(row=1, column=1, padx=10, pady=5)
        
        # Company
        ttk.Label(dialog, text="Company:").grid(row=2, column=0, sticky="w", padx=10, pady=5)
        company_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=company_var, width=43).grid(row=2, column=1, padx=10, pady=5)
        
        # Role
        ttk.Label(dialog, text="Role:").grid(row=3, column=0, sticky="w", padx=10, pady=5)
        role_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=role_var, width=43).grid(row=3, column=1, padx=10, pady=5)
        
        # Package
        ttk.Label(dialog, text="Package:").grid(row=4, column=0, sticky="w", padx=10, pady=5)
        package_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=package_var, width=43).grid(row=4, column=1, padx=10, pady=5)
        
        # Offer Date
        ttk.Label(dialog, text="Offer Date (YYYY-MM-DD):").grid(row=5, column=0, sticky="w", padx=10, pady=5)
        date_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=date_var, width=43).grid(row=5, column=1, padx=10, pady=5)
        
        # On Campus
        ttk.Label(dialog, text="On Campus:").grid(row=6, column=0, sticky="w", padx=10, pady=5)
        campus_var = tk.StringVar(value="1")
        campus_combo = ttk.Combobox(dialog, textvariable=campus_var, width=40, state="readonly")
        campus_combo['values'] = ["1 - Yes", "0 - No"]
        campus_combo.current(0)
        campus_combo.grid(row=6, column=1, padx=10, pady=5)
        
        # Location
        ttk.Label(dialog, text="Location:").grid(row=7, column=0, sticky="w", padx=10, pady=5)
        location_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=location_var, width=43).grid(row=7, column=1, padx=10, pady=5)
        
        # Remarks
        ttk.Label(dialog, text="Remarks:").grid(row=8, column=0, sticky="w", padx=10, pady=5)
        remarks_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=remarks_var, width=43).grid(row=8, column=1, padx=10, pady=5)
        
        result = {"success": False}
        
        def save_placement():
            # Parse selections
            student_str = student_var.get()
            alumni_str = alumni_var.get()
            
            student_id = None
            if student_str and not student_str.startswith("None"):
                student_id = int(student_str.split(' - ')[0])
            
            alumni_id = None
            if alumni_str and not alumni_str.startswith("None"):
                alumni_id = int(alumni_str.split(' - ')[0])
            
            company = company_var.get().strip()
            if not company:
                messagebox.showerror("Required", "Company name is required!")
                return
            
            campus_val = int(campus_var.get().split(' - ')[0])
            
            try:
                self.db.execute(
                    "INSERT INTO Placement (Student_ID, Alumni_ID, Company, Role, Package, Offer_Date, On_Campus, Location, Remarks) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (student_id, alumni_id, company, role_var.get().strip() or None, package_var.get().strip() or None, 
                     date_var.get().strip() or None, campus_val, location_var.get().strip() or None, remarks_var.get().strip() or None)
                )
                self.db.commit()
                messagebox.showinfo("Success", "Placement added successfully!")
                result["success"] = True
                dialog.destroy()
            except Exception as e:
                messagebox.showerror("Error", f"Could not add placement:\n\n{e}")
        
        # Buttons
        btn_frame = ttk.Frame(dialog)
        btn_frame.grid(row=9, column=0, columnspan=2, pady=15)
        ttk.Button(btn_frame, text="Save", command=save_placement).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side="left", padx=5)
        
        dialog.wait_window()
        
        if result["success"]:
            self.refresh_placements()
            self._refresh_stats()

    def edit_placement_dialog(self):
        sel = self.placements_tree.selection()
        if not sel:
            messagebox.showwarning("Select","Select a placement to edit"); return
        pid = self.placements_tree.item(sel[0])["values"][0]
        row = self.db.query_one("SELECT * FROM Placement WHERE Placement_ID = %s", (pid,))
        if not row:
            messagebox.showerror("Not found","Placement not found"); return
        dlg = RecordDialog(self, title="Edit Placement", fields=[
            ("Placement_ID","int", str(row["Placement_ID"])),
            ("Student_ID","int", str(row.get("Student_ID") or "")),
            ("Alumni_ID","int", str(row.get("Alumni_ID") or "")),
            ("Company","text", row.get("Company") or ""),
            ("Role","text", row.get("Role") or ""),
            ("Package","text", row.get("Package") or ""),
            ("Offer_Date (YYYY-MM-DD)","text", row.get("Offer_Date") or ""),
            ("On_Campus (0/1)","int", str(row.get("On_Campus") or "0")),
            ("Location","text", row.get("Location") or ""),
            ("Remarks","text", row.get("Remarks") or ""),
        ], readonly_fields=["Placement_ID"])
        if dlg.result:
            v = dlg.result
            try:
                self.db.execute("UPDATE Placement SET Student_ID=%s, Alumni_ID=%s, Company=%s, Role=%s, Package=%s, Offer_Date=%s, On_Campus=%s, Location=%s, Remarks=%s WHERE Placement_ID=%s",
                                (to_int(v["Student_ID"]), to_int(v["Alumni_ID"]), v["Company"], v.get("Role"), v.get("Package"), v.get("Offer_Date (YYYY-MM-DD)"), to_int(v.get("On_Campus (0/1)")), v.get("Location"), v.get("Remarks"), int(v["Placement_ID"])))
                self.db.commit(); messagebox.showinfo("OK","Placement updated"); self.refresh_placements()
            except Exception as e:
                messagebox.showerror("Error updating placement", str(e))
    
    def delete_placement(self):
        sel = self.placements_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select a placement to delete")
            return
        pid = self.placements_tree.item(sel[0])["values"][0]
        company = self.placements_tree.item(sel[0])["values"][3]
        if messagebox.askyesno("Confirm", f"Delete placement at {company} (ID: {pid})?"):
            try:
                self.db.execute("DELETE FROM Placement WHERE Placement_ID = %s", (pid,))
                self.db.commit()
                messagebox.showinfo("Success", "Placement deleted successfully")
                self.refresh_placements(); self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Delete failed", str(e))

    # -----------------------
    # INTERNSHIPS TAB
    # -----------------------
    def _build_internships_tab(self, frame):
        f = frame
        top = ttk.Frame(f); top.pack(fill="x", padx=6, pady=6)
        ttk.Label(top, text="Internships", font=("Segoe UI",12)).pack(side="left")
        ttk.Button(top, text="Add Internship", command=self.add_intern_dialog).pack(side="right")
        ttk.Button(top, text="Export CSV", command=lambda: self.export_table("Internship")).pack(side="right", padx=6)

        cols = ("Internship_ID","Student_ID","Alumni_ID","Company","Role","Duration","Start_Date","End_Date","Mode")
        tree = ttk.Treeview(f, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=130)
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        tree.bind("<Double-1>", lambda e: self.edit_intern_dialog())
        self.intern_tree = tree
        
        bottom = ttk.Frame(f)
        bottom.pack(fill="x", padx=6, pady=6)
        ttk.Button(bottom, text="Edit Selected", command=self.edit_intern_dialog).pack(side="left")
        ttk.Button(bottom, text="Delete Selected", command=self.delete_internship).pack(side="left", padx=6)
        
        self.refresh_interns()

    def refresh_interns(self):
        rows = self.db.query_all("SELECT Internship_ID, Student_ID, Alumni_ID, Company, Role, Duration, Start_Date, End_Date, Mode FROM Internship")
        self.intern_tree.delete(*self.intern_tree.get_children())
        for r in rows:
            self.intern_tree.insert("", "end", values=[r.get(c,"") for c in ("Internship_ID","Student_ID","Alumni_ID","Company","Role","Duration","Start_Date","End_Date","Mode")])

    def add_intern_dialog(self):
        dlg = RecordDialog(self, title="Add Internship", fields=[
            ("Student_ID","int"),
            ("Alumni_ID","int"),
            ("Company","text"),
            ("Role","text"),
            ("Duration","text"),
            ("Stipend","text"),
            ("Start_Date (YYYY-MM-DD)","text"),
            ("End_Date (YYYY-MM-DD)","text"),
            ("Mode","text"),
            ("Remarks","text"),
        ])
        if dlg.result:
            v = dlg.result
            try:
                self.db.execute("INSERT INTO Internship (Student_ID, Alumni_ID, Company, Role, Duration, Stipend, Start_Date, End_Date, Mode, Remarks) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                                (to_int(v["Student_ID"]), to_int(v["Alumni_ID"]), v["Company"], v.get("Role"), v.get("Duration"), v.get("Stipend"), v.get("Start_Date (YYYY-MM-DD)"), v.get("End_Date (YYYY-MM-DD)"), v.get("Mode"), v.get("Remarks")))
                self.db.commit(); messagebox.showinfo("OK","Internship added"); self.refresh_interns(); self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Error adding internship", str(e))

    def edit_intern_dialog(self):
        sel = self.intern_tree.selection()
        if not sel:
            messagebox.showwarning("Select","Select an internship to edit"); return
        iid = self.intern_tree.item(sel[0])["values"][0]
        row = self.db.query_one("SELECT * FROM Internship WHERE Internship_ID = %s", (iid,))
        if not row:
            messagebox.showerror("Not found","Internship not found"); return
        dlg = RecordDialog(self, title="Edit Internship", fields=[
            ("Internship_ID","int", str(row["Internship_ID"])),
            ("Student_ID","int", str(row.get("Student_ID") or "")),
            ("Alumni_ID","int", str(row.get("Alumni_ID") or "")),
            ("Company","text", row.get("Company") or ""),
            ("Role","text", row.get("Role") or ""),
            ("Duration","text", row.get("Duration") or ""),
            ("Stipend","text", row.get("Stipend") or ""),
            ("Start_Date (YYYY-MM-DD)","text", row.get("Start_Date") or ""),
            ("End_Date (YYYY-MM-DD)","text", row.get("End_Date") or ""),
            ("Mode","text", row.get("Mode") or ""),
            ("Remarks","text", row.get("Remarks") or ""),
        ], readonly_fields=["Internship_ID"])
        if dlg.result:
            v = dlg.result
            try:
                self.db.execute("UPDATE Internship SET Student_ID=%s, Alumni_ID=%s, Company=%s, Role=%s, Duration=%s, Stipend=%s, Start_Date=%s, End_Date=%s, Mode=%s, Remarks=%s WHERE Internship_ID=%s",
                                (to_int(v["Student_ID"]), to_int(v["Alumni_ID"]), v["Company"], v.get("Role"), v.get("Duration"), v.get("Stipend"), v.get("Start_Date (YYYY-MM-DD)"), v.get("End_Date (YYYY-MM-DD)"), v.get("Mode"), v.get("Remarks"), int(v["Internship_ID"])))
                self.db.commit(); messagebox.showinfo("OK","Internship updated"); self.refresh_interns()
            except Exception as e:
                messagebox.showerror("Error updating internship", str(e))
    
    def delete_internship(self):
        sel = self.intern_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Select an internship to delete")
            return
        iid = self.intern_tree.item(sel[0])["values"][0]
        company = self.intern_tree.item(sel[0])["values"][3]
        if messagebox.askyesno("Confirm", f"Delete internship at {company} (ID: {iid})?"):
            try:
                self.db.execute("DELETE FROM Internship WHERE Internship_ID = %s", (iid,))
                self.db.commit()
                messagebox.showinfo("Success", "Internship deleted successfully")
                self.refresh_interns(); self._refresh_stats()
            except Exception as e:
                messagebox.showerror("Delete failed", str(e))

    # -----------------------
    # Help & Resources Tab
    # -----------------------
    def _build_help_tab(self, frame):
        f = frame
        top = ttk.Frame(f); top.pack(fill="x", pady=6, padx=6)
        ttk.Label(top, text="Help & Resources", font=("Segoe UI",12)).pack(side="left")
        ttk.Button(top, text="Seed Sample Help", command=self.seed_help).pack(side="right")
        ttk.Button(top, text="Export CSV", command=lambda: self.export_table("Placement_Help")).pack(side="right", padx=6)

        cols = ("Help_ID","Title","Description","Link","Created_On")
        tree = ttk.Treeview(f, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=180)
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        self.help_tree = tree
        self.refresh_help()

    def refresh_help(self):
        rows = self.db.query_all("SELECT Help_ID, Title, Description, Link, Created_On FROM Placement_Help")
        self.help_tree.delete(*self.help_tree.get_children())
        for r in rows:
            self.help_tree.insert("", "end", values=[r.get(c,"") for c in ("Help_ID","Title","Description","Link","Created_On")])

    def seed_help(self):
        try:
            self.db.execute("INSERT INTO Placement_Help (Title, Description, Link) VALUES (%s, %s, %s)",
                            ("Coding Interview Roadmap", "Systematic roadmap: DS&A -> Mock interviews -> System design basics -> Behavioral preparation", "https://resources.example.com/coding-roadmap"))
            self.db.execute("INSERT INTO Internship_Help (Title, Description, Link) VALUES (%s, %s, %s)",
                            ("Where to Find Internships", "College T&P, LinkedIn, Internshala, AngelList, company career pages", "https://resources.example.com/find-interns"))
            self.db.commit()
            messagebox.showinfo("Seeded", "Sample help content added")
            self.refresh_help()
        except Exception as e:
            messagebox.showerror("Seed failed", str(e))

    # -----------------------
    # REPORTS TAB (enhanced)
    # -----------------------
    def _build_reports_tab(self, frame):
        f = frame
        top = ttk.Frame(f); top.pack(fill="x", padx=6, pady=6)
        ttk.Label(top, text="Reports", font=("Segoe UI",12)).pack(side="left")
        
        # Report buttons
        btn_frame = ttk.Frame(top)
        btn_frame.pack(side="right")
        ttk.Button(btn_frame, text="Student Performance Report", command=self.report_student_performance).pack(side="left", padx=3)
        ttk.Button(btn_frame, text="Alumni Placements (>= 9.0 CGPA)", command=self.report_top_alumni).pack(side="left", padx=3)
        ttk.Button(btn_frame, text="Student Enrollment Details", command=self.report_student_enrollments).pack(side="left", padx=3)
        ttk.Button(btn_frame, text="Clear Report", command=self.clear_report).pack(side="left", padx=3)

        # Report display area with scrollbar
        text_frame = ttk.Frame(f)
        text_frame.pack(fill="both", expand=True, padx=6, pady=6)
        
        scrollbar = ttk.Scrollbar(text_frame)
        scrollbar.pack(side="right", fill="y")
        
        self.reports_text = tk.Text(text_frame, height=20, yscrollcommand=scrollbar.set, font=("Courier", 10))
        self.reports_text.pack(fill="both", expand=True)
        scrollbar.config(command=self.reports_text.yview)

    def clear_report(self):
        """Clear the report display"""
        self.reports_text.delete("1.0", "end")

    def report_student_performance(self):
        """Show comprehensive student performance report with CGPA calculation"""
        self.reports_text.delete("1.0", "end")
        self.reports_text.insert("end", "=" * 120 + "\n")
        self.reports_text.insert("end", "STUDENT PERFORMANCE REPORT\n")
        self.reports_text.insert("end", "=" * 120 + "\n\n")
        
        try:
            # Get all students with their enrollment and grade info
            query = """
                SELECT 
                    s.Student_ID,
                    s.Name,
                    s.Email,
                    s.Year_of_Study,
                    d.Dept_Name,
                    COUNT(DISTINCT e.Course_ID) as Courses_Enrolled,
                    GROUP_CONCAT(DISTINCT CONCAT(c.Course_Name, ' (', e.Grade, ')') SEPARATOR ', ') as Course_Grades,
                    AVG(CASE 
                        WHEN e.Grade = 'A+' THEN 10
                        WHEN e.Grade = 'A' THEN 9
                        WHEN e.Grade = 'B+' THEN 8
                        WHEN e.Grade = 'B' THEN 7
                        WHEN e.Grade = 'C+' THEN 6
                        WHEN e.Grade = 'C' THEN 5
                        WHEN e.Grade = 'D' THEN 4
                        WHEN e.Grade = 'F' THEN 0
                        ELSE NULL
                    END) as CGPA
                FROM Student s
                LEFT JOIN Department d ON s.Department_ID = d.Department_ID
                LEFT JOIN Enrollment e ON s.Student_ID = e.Student_ID
                LEFT JOIN Course c ON e.Course_ID = c.Course_ID
                GROUP BY s.Student_ID, s.Name, s.Email, s.Year_of_Study, d.Dept_Name
                ORDER BY CGPA DESC, s.Name
            """
            rows = self.db.query_all(query)
            
            if not rows:
                self.reports_text.insert("end", "No student data available.\n")
                return
            
            # Header
            header = f"{'ID':<8} {'Name':<25} {'Dept':<20} {'Year':<6} {'Enrolled':<10} {'CGPA':<8}\n"
            self.reports_text.insert("end", header)
            self.reports_text.insert("end", "-" * 120 + "\n")
            
            for r in rows:
                cgpa = r.get('CGPA')
                cgpa_str = f"{cgpa:.2f}" if cgpa is not None else "N/A"
                
                line = f"{r['Student_ID']:<8} {r['Name']:<25} {r.get('Dept_Name') or 'N/A':<20} "
                line += f"{r.get('Year_of_Study') or 'N/A':<6} {r.get('Courses_Enrolled') or 0:<10} {cgpa_str:<8}\n"
                self.reports_text.insert("end", line)
                
                # Show course grades if available
                if r.get('Course_Grades'):
                    self.reports_text.insert("end", f"         Courses: {r['Course_Grades']}\n")
                self.reports_text.insert("end", "\n")
            
            # Summary statistics
            self.reports_text.insert("end", "\n" + "=" * 120 + "\n")
            self.reports_text.insert("end", "SUMMARY STATISTICS\n")
            self.reports_text.insert("end", "=" * 120 + "\n")
            
            total_students = len(rows)
            students_with_grades = len([r for r in rows if r.get('CGPA') is not None])
            avg_cgpa = sum([r['CGPA'] for r in rows if r.get('CGPA') is not None]) / students_with_grades if students_with_grades > 0 else 0
            
            self.reports_text.insert("end", f"Total Students: {total_students}\n")
            self.reports_text.insert("end", f"Students with Grades: {students_with_grades}\n")
            self.reports_text.insert("end", f"Average CGPA: {avg_cgpa:.2f}\n")
            
            # Grade distribution
            high_performers = len([r for r in rows if r.get('CGPA') and r['CGPA'] >= 8.0])
            good_performers = len([r for r in rows if r.get('CGPA') and 6.0 <= r['CGPA'] < 8.0])
            avg_performers = len([r for r in rows if r.get('CGPA') and r['CGPA'] < 6.0])
            
            self.reports_text.insert("end", f"\nGrade Distribution:\n")
            self.reports_text.insert("end", f"  High Performers (CGPA >= 8.0): {high_performers}\n")
            self.reports_text.insert("end", f"  Good Performers (6.0 <= CGPA < 8.0): {good_performers}\n")
            self.reports_text.insert("end", f"  Average Performers (CGPA < 6.0): {avg_performers}\n")
            
        except Exception as e:
            self.reports_text.insert("end", f"\nError generating report: {e}\n")

    def report_student_enrollments(self):
        """Show detailed enrollment report for each student"""
        self.reports_text.delete("1.0", "end")
        self.reports_text.insert("end", "=" * 120 + "\n")
        self.reports_text.insert("end", "STUDENT ENROLLMENT DETAILS REPORT\n")
        self.reports_text.insert("end", "=" * 120 + "\n\n")
        
        try:
            query = """
                SELECT 
                    s.Student_ID,
                    s.Name,
                    s.Email,
                    s.Year_of_Study,
                    d.Dept_Name,
                    c.Course_ID,
                    c.Course_Name,
                    c.Credits,
                    e.Semester,
                    e.Grade
                FROM Student s
                LEFT JOIN Department d ON s.Department_ID = d.Department_ID
                LEFT JOIN Enrollment e ON s.Student_ID = e.Student_ID
                LEFT JOIN Course c ON e.Course_ID = c.Course_ID
                ORDER BY s.Student_ID, c.Course_Name
            """
            rows = self.db.query_all(query)
            
            if not rows:
                self.reports_text.insert("end", "No enrollment data available.\n")
                return
            
            current_student = None
            total_credits = 0
            
            for r in rows:
                if current_student != r['Student_ID']:
                    if current_student is not None:
                        self.reports_text.insert("end", f"   Total Credits: {total_credits}\n")
                        self.reports_text.insert("end", "\n")
                    
                    current_student = r['Student_ID']
                    total_credits = 0
                    
                    self.reports_text.insert("end", f"\nStudent ID: {r['Student_ID']}\n")
                    self.reports_text.insert("end", f"Name: {r['Name']}\n")
                    self.reports_text.insert("end", f"Email: {r['Email'] or 'N/A'}\n")
                    self.reports_text.insert("end", f"Department: {r.get('Dept_Name') or 'N/A'}\n")
                    self.reports_text.insert("end", f"Year: {r.get('Year_of_Study') or 'N/A'}\n")
                    self.reports_text.insert("end", "-" * 100 + "\n")
                    
                    if r.get('Course_Name'):
                        self.reports_text.insert("end", f"{'Course ID':<12} {'Course Name':<40} {'Credits':<10} {'Semester':<12} {'Grade':<8}\n")
                
                if r.get('Course_Name'):
                    line = f"{r['Course_ID']:<12} {r['Course_Name']:<40} {r.get('Credits') or 0:<10} "
                    line += f"{r.get('Semester') or 'N/A':<12} {r.get('Grade') or 'N/A':<8}\n"
                    self.reports_text.insert("end", line)
                    total_credits += r.get('Credits') or 0
            
            if current_student is not None:
                self.reports_text.insert("end", f"   Total Credits: {total_credits}\n")
                
        except Exception as e:
            self.reports_text.insert("end", f"\nError generating report: {e}\n")

    def report_top_alumni(self):
        """Show top alumni with high CGPA and their placements"""
        self.reports_text.delete("1.0", "end")
        self.reports_text.insert("end", "=" * 120 + "\n")
        self.reports_text.insert("end", "TOP ALUMNI REPORT (CGPA >= 9.0)\n")
        self.reports_text.insert("end", "=" * 120 + "\n\n")
        
        try:
            rows = self.db.query_all("""
                SELECT 
                    a.Alumni_ID, 
                    a.Name, 
                    a.Email,
                    a.CGPA, 
                    a.Graduation_Year,
                    d.Dept_Name,
                    p.Company, 
                    p.Role,
                    p.Package
                FROM Alumni a 
                LEFT JOIN Department d ON a.Department_ID = d.Department_ID
                LEFT JOIN Placement p ON a.Alumni_ID = p.Alumni_ID 
                WHERE a.CGPA >= %s 
                ORDER BY a.CGPA DESC, a.Name
            """, (9.0,))
            
            if not rows:
                self.reports_text.insert("end", "No alumni with CGPA >= 9.0\n")
                return
            
            header = f"{'ID':<8} {'Name':<25} {'CGPA':<8} {'Grad Year':<12} {'Department':<20} {'Company':<25} {'Role':<20}\n"
            self.reports_text.insert("end", header)
            self.reports_text.insert("end", "-" * 120 + "\n")
            
            for r in rows:
                line = f"{r['Alumni_ID']:<8} {r['Name']:<25} {r['CGPA']:<8.2f} {r.get('Graduation_Year') or 'N/A':<12} "
                line += f"{r.get('Dept_Name') or 'N/A':<20} {r.get('Company') or 'Not Placed':<25} {r.get('Role') or '-':<20}\n"
                self.reports_text.insert("end", line)
                
                if r.get('Package'):
                    self.reports_text.insert("end", f"         Package: {r['Package']}\n")
                if r.get('Email'):
                    self.reports_text.insert("end", f"         Email: {r['Email']}\n")
                self.reports_text.insert("end", "\n")
            
            # Summary
            self.reports_text.insert("end", "\n" + "=" * 120 + "\n")
            self.reports_text.insert("end", f"Total High-Performing Alumni: {len(rows)}\n")
            placed = len([r for r in rows if r.get('Company')])
            self.reports_text.insert("end", f"Placed Alumni: {placed}\n")
            self.reports_text.insert("end", f"Placement Rate: {(placed/len(rows)*100):.1f}%\n")
            
        except Exception as e:
            self.reports_text.insert("end", f"\nError generating report: {e}\n")

    # -----------------------
    # Exports & utilities
    # -----------------------
    def export_table(self, table):
        # select columns
        mapping = {
            "Student": ("Student_ID","Name","Email","Phone","DOB","Year_of_Study","Department_ID"),
            "Alumni": ("Alumni_ID","Name","Email","Phone","DOB","Graduation_Year","CGPA","Department_ID","Notes"),
            "Instructor": ("Instructor_ID","Name","Email","Phone","DOJ","Qualification","Department_ID","No_of_Courses_Taught"),
            "Course": ("Course_ID","Course_Name","Credits","Course_Level","No_of_Students_Enrolled","Department_ID"),
            "Enrollment": ("Enrollment_ID","Student_ID","Course_ID","Semester","Grade"),
            "Placement": ("Placement_ID","Student_ID","Alumni_ID","Company","Role","Package","Offer_Date","On_Campus","Location","Remarks"),
            "Internship": ("Internship_ID","Student_ID","Alumni_ID","Company","Role","Duration","Stipend","Start_Date","End_Date","Mode","Remarks"),
            "Placement_Help": ("Help_ID","Title","Description","Link","Created_On"),
        }
        cols = mapping.get(table)
        if not cols:
            messagebox.showinfo("Export", "Table export not configured for: " + table); return
        rows = self.db.query_all(f"SELECT {', '.join(cols)} FROM {table}")
        if not rows:
            messagebox.showinfo("Export", "No data to export")
            return
        fn = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files","*.csv")], initialfile=f"{table}.csv")
        if not fn:
            return
        try:
            export_to_csv(rows, cols, fn)
            messagebox.showinfo("Exported", f"Exported {len(rows)} rows to {fn}")
        except Exception as e:
            messagebox.showerror("Export failed", str(e))

    def _export_current(self):
        # pick current tab's name and export mapping
        idx = self.nb.index(self.nb.select())
        title = self.nb.tab(idx, "text")
        map_title = {
            "Students":"Student",
            "Alumni":"Alumni",
            "Instructors":"Instructor",
            "Courses":"Course",
            "Enrollment":"Enrollment",
            "Placements":"Placement",
            "Internships":"Internship",
            "Help & Resources":"Placement_Help",
        }.get(title)
        if map_title:
            self.export_table(map_title)
        else:
            messagebox.showinfo("Export", "No export configured for this tab")

# ============================
# Small generic record dialog utility
# ============================
class RecordDialog(simpledialog.Dialog):
    def __init__(self, parent, title=None, fields=None, readonly_fields=None):
        self.fields = fields or []
        self.readonly_fields = set(readonly_fields or [])
        self.result = None
        super().__init__(parent, title=title)

    def body(self, master):
        self.vars = {}
        self.entries = []
        for r, (label, ftype, *rest) in enumerate([ (f if isinstance(f, tuple) else (f,"text")) for f in self.fields ]):
            default = rest[0] if rest else ""
            ttk.Label(master, text=label).grid(row=r, column=0, sticky="w", padx=6, pady=4)
            v = tk.StringVar(value=default)
            e = ttk.Entry(master, textvariable=v, width=45)
            e.grid(row=r, column=1, sticky="we", padx=6)
            if label in self.readonly_fields:
                e.state(["readonly"])
            self.vars[label] = v
            self.entries.append(e)
        return self.entries[0] if self.entries else None

    def apply(self):
        self.result = {k: v.get().strip() for k, v in self.vars.items()}

# ============================
# Start app
# ============================
def main():
    app = CourseMgmtApp()
    app.refresh_all()
    app.mainloop()
    try:
        app.db.close()
    except Exception:
        pass

if __name__ == "__main__":
    main()
