import tkinter as tk
from datetime import date
from tkinter import messagebox
import ttkbootstrap as ttk
from ttkbootstrap.constants import BOTH, END, LEFT, RIGHT, X
from mysql.connector import Error

from DBAPP import (
    ADMIN_PASSKEY,
    BRANCH_HEADERS,
    BRANCH_REVENUE_REPORT_HEADERS,
    CUSTOMER_ENGAGEMENT_REPORT_HEADERS,
    CUSTOMER_HEADERS,
    EMPLOYEE_HEADERS,
    EMPLOYEE_PASSKEY,
    ORDER_HEADERS,
    SERVICE_RATES,
    create_connection,
    fetch_record,
    generate_branch_code,
    generate_customer_id,
    generate_employee_id,
    generate_order_id,
    get_branch_revenue_report,
    get_customer_engagement_report,
    record_exists,
    validate_email,
    validate_mobile,
    verify_passkey,
)


class LaundromatGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Laundromat Database System")
        self.root.geometry("1220x740")

        self.build_passkey_bar()
        self.build_tabs()
        self.build_status_bar()

    def set_status(self, message, is_error=False):
        prefix = "Error: " if is_error else ""
        self.status_var.set(f"{prefix}{message}")

    def show_error(self, title, message):
        self.set_status(message, is_error=True)
        messagebox.showerror(title, message)

    def show_info(self, title, message):
        self.set_status(message, is_error=False)
        messagebox.showinfo(title, message)

    def get_admin_pk(self):
        pk = self.admin_pk_var.get().strip()
        if not verify_passkey(pk, ADMIN_PASSKEY, "administrator"):
            self.show_error("Access Denied", "Invalid administrator passkey.")
            return None
        return pk

    def get_emp_pk(self):
        pk = self.emp_pk_var.get().strip()
        if not verify_passkey(pk, EMPLOYEE_PASSKEY, "employee"):
            self.show_error("Access Denied", "Invalid employee passkey.")
            return None
        return pk



    # =================================================================
    # TOP PASSKEY BAR & STATUS BAR
    # =================================================================

    def build_passkey_bar(self):
        bar = ttk.Labelframe(self.root, text="Session Passkeys", padding=10)
        bar.pack(fill=X, padx=12, pady=(10, 6))

        ttk.Label(bar, text="Admin Passkey:").pack(side=LEFT, padx=(0, 6))
        self.admin_pk_var = tk.StringVar()
        ttk.Entry(bar, textvariable=self.admin_pk_var, show="*", width=18).pack(
            side=LEFT, padx=(0, 16)
        )

        ttk.Label(bar, text="Employee Passkey:").pack(side=LEFT, padx=(0, 6))
        self.emp_pk_var = tk.StringVar()
        ttk.Entry(bar, textvariable=self.emp_pk_var, show="*", width=18).pack(
            side=LEFT, padx=(0, 16)
        )

        ttk.Button(
            bar,
            text="Clear Keys",
            bootstyle="secondary-outline",
            command=self.clear_keys,
        ).pack(side=RIGHT)

    def clear_keys(self):
        self.admin_pk_var.set("")
        self.emp_pk_var.set("")
        self.set_status("Cleared session passkeys.")

    def build_status_bar(self):
        self.status_var = tk.StringVar(value="Ready.")
        status_bar = ttk.Label(
            self.root,
            textvariable=self.status_var,
            relief="sunken",
            padding=(10, 6),
        )
        status_bar.pack(fill=X, padx=12, pady=(0, 10))

    def create_table(self, parent, headers, height=11):
        frame = ttk.Frame(parent)
        frame.pack(fill=BOTH, expand=True, padx=10, pady=(4, 10))

        tree = ttk.Treeview(frame, columns=headers, show="headings", height=height)
        for col in headers:
            tree.heading(col, text=col)
            tree.column(col, width=115, anchor="center")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        return tree

    def populate_tree(self, tree, rows):
        tree.delete(*tree.get_children())
        for row in rows:
            tree.insert("", END, values=row)

    def build_tabs(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=BOTH, expand=True, padx=12, pady=6)

        self.build_branch_tab()
        self.build_employee_tab()
        self.build_customer_tab()
        self.build_order_tab()
        self.build_reports_tab()



    # =================================================================
    # 1. BRANCHES TAB (ADMIN)
    # =================================================================

    def build_branch_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Branches")

        top = ttk.Frame(tab, padding=(10, 8, 10, 0))
        top.pack(fill=X)

        ttk.Label(top, text="Search Code / City:").pack(side=LEFT, padx=(0, 6))
        self.br_search_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.br_search_var, width=18).pack(side=LEFT, padx=(0, 6))

        ttk.Button(top, text="Load All", bootstyle="primary", command=self.load_branches).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(
            top, text="Filter by City", bootstyle="info-outline", command=self.filter_branches_city
        ).pack(side=LEFT, padx=(0, 6))
        ttk.Button(
            top, text="Search Code", bootstyle="info-outline", command=self.search_branch_code
        ).pack(side=LEFT, padx=(0, 6))
        ttk.Button(
            top, text="Load Selected", bootstyle="secondary-outline", command=self.preview_selected_branch
        ).pack(side=LEFT)

        self.branch_tree = self.create_table(tab, BRANCH_HEADERS, height=9)

        form = ttk.Labelframe(tab, text="Add / Update / Delete Branch (Admin)", padding=10)
        form.pack(fill=X, padx=10, pady=(0, 10))

        self.br_code_var = tk.StringVar()
        self.br_name_var = tk.StringVar()
        self.br_phone_var = tk.StringVar()
        self.br_email_var = tk.StringVar()
        self.br_street_var = tk.StringVar()
        self.br_city_var = tk.StringVar()
        self.br_status_var = tk.StringVar(value="")

        fields_r1 = [
            ("Code (auto if blank):", self.br_code_var, 12),
            ("Name:", self.br_name_var, 20),
            ("Phone (11 digits):", self.br_phone_var, 16),
            ("Email:", self.br_email_var, 24),
        ]
        r1 = ttk.Frame(form)
        r1.pack(fill=X, pady=(0, 6))
        for lbl, var, w in fields_r1:
            ttk.Label(r1, text=lbl).pack(side=LEFT, padx=(0, 4))
            ttk.Entry(r1, textvariable=var, width=w).pack(side=LEFT, padx=(0, 12))

        r2 = ttk.Frame(form)
        r2.pack(fill=X, pady=(0, 8))
        ttk.Label(r2, text="Street:").pack(side=LEFT, padx=(0, 4))
        ttk.Entry(r2, textvariable=self.br_street_var, width=22).pack(side=LEFT, padx=(0, 12))

        ttk.Label(r2, text="City:").pack(side=LEFT, padx=(0, 4))
        ttk.Entry(r2, textvariable=self.br_city_var, width=18).pack(side=LEFT, padx=(0, 12))

        ttk.Label(r2, text="Status (Update):").pack(side=LEFT, padx=(0, 4))
        ttk.Combobox(
            r2,
            textvariable=self.br_status_var,
            values=["", "in operation", "permanently closed"],
            width=18,
            state="readonly",
        ).pack(side=LEFT, padx=(0, 12))

        btns = ttk.Frame(form)
        btns.pack(fill=X)
        ttk.Button(btns, text="Add Branch", bootstyle="success", command=self.add_branch_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Update Branch", bootstyle="warning", command=self.update_branch_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Delete Branch", bootstyle="danger", command=self.delete_branch_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Clear Form", bootstyle="secondary-outline", command=self.clear_branch_form).pack(
            side=RIGHT
        )

    def clear_branch_form(self):
        for v in (
            self.br_code_var,
            self.br_name_var,
            self.br_phone_var,
            self.br_email_var,
            self.br_street_var,
            self.br_city_var,
        ):
            v.set("")
        self.br_status_var.set("")

    def preview_selected_branch(self):
        sel = self.branch_tree.selection()
        if not sel:
            self.show_error("Selection Required", "Select a branch row in the table first.")
            return
        vals = self.branch_tree.item(sel[0], "values")
        self.br_code_var.set(vals[0])
        self.br_name_var.set(vals[1])
        self.br_phone_var.set(vals[2])
        self.br_email_var.set(vals[3])
        self.br_street_var.set(vals[4])
        self.br_city_var.set(vals[5])
        self.br_status_var.set(vals[6])
        self.set_status(f"Loaded branch '{vals[0]}' into form.")

    def load_branches(self):
        if not self.get_admin_pk():
            return
        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT * FROM branch ORDER BY branchCode;")
            rows = cursor.fetchall()
            self.populate_tree(self.branch_tree, rows)
            self.set_status(f"Loaded {len(rows)} branch record(s).")
        except Error as e:
            self.show_error("Query Error", f"Error while viewing branches: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def filter_branches_city(self):
        if not self.get_admin_pk():
            return
        city = self.br_search_var.get().strip()
        if not city:
            self.show_error("Validation Error", "Enter a city name to filter by city.")
            return
        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute(
                "SELECT * FROM branch WHERE LOWER(city) = %s ORDER BY branchCode;",
                (city.lower(),),
            )
            rows = cursor.fetchall()
            self.populate_tree(self.branch_tree, rows)
            if not rows:
                self.show_error("Not found", f"{city} does not exist in the database. Perhaps a typo?")
                return
            self.set_status(f"Found {len(rows)} branch(es) in '{city}'.")
        except Error as e:
            self.show_error("Query Error", f"Error while filtering branches: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def search_branch_code(self):
        if not self.get_admin_pk():
            return
        code = self.br_search_var.get().strip().upper()
        if not code:
            self.show_error("Validation Error", "Enter a branch code (e.g., B01).")
            return
        row = fetch_record("branch", "branchCode", code)
        if not row:
            self.show_error("Not Found", f"Branch '{code}' does not exist.")
            return
        self.populate_tree(self.branch_tree, [row])
        self.set_status(f"Displayed branch '{code}'.")

    def add_branch_gui(self):
        if not self.get_admin_pk():
            return
        name = self.br_name_var.get().strip()
        phone = self.br_phone_var.get().strip()
        email = self.br_email_var.get().strip()
        street = self.br_street_var.get().strip()
        city = self.br_city_var.get().strip()
        manual_code = self.br_code_var.get().strip() or None

        if not all([name, phone, email, street, city]):
            self.show_error("Validation Error", "Name, Phone, Email, Street, and City are required.")
            return
        if not validate_mobile(phone):
            self.show_error("Validation Error", "Branch mobile number must be 11 digits.")
            return
        if not validate_email(email):
            self.show_error(
                "Validation Error",
                "Email must end with @gmail.com, @yahoo.com, or @outlook.com.",
            )
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            code = generate_branch_code(cursor, manual_code)
            if record_exists(cursor, "branch", "branchCode", code):
                self.show_error("Duplicate Code", f"Branch code '{code}' already exists.")
                return
            status = "in operation"
            query = """
                INSERT INTO branch (
                    branchCode, branchName, branchMobileNumber, branchEmail,
                    streetAddress, city, branchStatus
                ) VALUES (%s, %s, %s, %s, %s, %s, %s);
            """
            cursor.execute(
                query,
                (code, name, phone, email.lower(), street, city, status),
            )
            conn.commit()
            self.load_branches()
            self.clear_branch_form()
            self.show_info("Success", f"Added branch '{name}' ({code}) with status '{status}'.")
        except ValueError as ve:
            self.show_error("Validation Error", str(ve))
        except Error as e:
            self.show_error("Database Error", f"Error while adding branch: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def update_branch_gui(self):
        if not self.get_admin_pk():
            return
        code = self.br_code_var.get().strip().upper()
        if not code:
            self.show_error("Validation Error", "Target Branch Code is required for update.")
            return
        existing = fetch_record("branch", "branchCode", code)
        if not existing:
            self.show_error("Not Found", f"Branch '{code}' does not exist.")
            return

        new_name = self.br_name_var.get().strip() or None
        new_phone = self.br_phone_var.get().strip() or None
        new_email = self.br_email_var.get().strip() or None
        new_street = self.br_street_var.get().strip() or None
        new_city = self.br_city_var.get().strip() or None
        raw_status = self.br_status_var.get().strip()
        new_status = raw_status.lower() if raw_status else None

        if new_phone is not None and not validate_mobile(new_phone):
            self.show_error("Validation Error", "Updated mobile number must be 11 digits.")
            return
        if new_email is not None and not validate_email(new_email):
            self.show_error(
                "Validation Error",
                "Updated email must end with @gmail.com, @yahoo.com, or @outlook.com.",
            )
            return
        if new_status is not None and new_status not in ("in operation", "permanently closed"):
            self.show_error(
                "Validation Error",
                "Invalid branch status. Use 'in operation' or 'permanently closed'.",
            )
            return

        updates = []
        values = []
        if new_name is not None:
            updates.append("branchName = %s")
            values.append(new_name)
        if new_phone is not None:
            updates.append("branchMobileNumber = %s")
            values.append(new_phone)
        if new_email is not None:
            updates.append("branchEmail = %s")
            values.append(new_email.lower())
        if new_street is not None:
            updates.append("streetAddress = %s")
            values.append(new_street)
        if new_city is not None:
            updates.append("city = %s")
            values.append(new_city)
        if new_status is not None:
            updates.append("branchStatus = %s")
            values.append(new_status)

        if not updates:
            self.show_error("No Updates", "No updated fields provided.")
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            values.append(code)
            query = f"UPDATE branch SET {', '.join(updates)} WHERE branchCode = %s;"
            cursor.execute(query, tuple(values))
            conn.commit()
            self.load_branches()
            self.show_info("Success", f"Successfully updated branch '{code}'.")
        except Error as e:
            self.show_error("Database Error", f"Error while updating branch: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def delete_branch_gui(self):
        if not self.get_admin_pk():
            return
        code = self.br_code_var.get().strip().upper()
        if not code:
            self.show_error("Validation Error", "Target Branch Code is required for deletion.")
            return
        row = fetch_record("branch", "branchCode", code)
        if not row:
            self.show_error("Not Found", f"Branch '{code}' does not exist.")
            return

        summary = " | ".join(f"{h}: {v}" for h, v in zip(BRANCH_HEADERS, row))
        if not messagebox.askyesno("Confirm Delete", f"Delete branch '{code}'?\n\n{summary}"):
            self.set_status("Branch deletion cancelled.")
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM branch WHERE branchCode = %s;", (code,))
            conn.commit()
            self.load_branches()
            self.clear_branch_form()
            self.show_info("Deleted", f"Successfully deleted branch '{code}'.")
        except Error as e:
            self.show_error("Database Error", f"Error while deleting branch: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()



    # =================================================================
    # 2. EMPLOYEES TAB (ADMIN)
    # =================================================================

    def build_employee_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Employees")

        top = ttk.Frame(tab, padding=(10, 8, 10, 0))
        top.pack(fill=X)

        ttk.Label(top, text="Search ID / Year:").pack(side=LEFT, padx=(0, 6))
        self.emp_search_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.emp_search_var, width=18).pack(side=LEFT, padx=(0, 6))

        ttk.Button(top, text="Load All", bootstyle="primary", command=self.load_employees).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(
            top, text="Filter by Year", bootstyle="info-outline", command=self.filter_employees_year
        ).pack(side=LEFT, padx=(0, 6))
        ttk.Button(
            top, text="Search ID", bootstyle="info-outline", command=self.search_employee_id
        ).pack(side=LEFT, padx=(0, 6))
        ttk.Button(
            top, text="Load Selected", bootstyle="secondary-outline", command=self.preview_selected_employee
        ).pack(side=LEFT)

        self.employee_tree = self.create_table(tab, EMPLOYEE_HEADERS, height=9)

        form = ttk.Labelframe(tab, text="Add / Update / Delete Employee (Admin)", padding=10)
        form.pack(fill=X, padx=10, pady=(0, 10))

        self.emp_id_var = tk.StringVar()
        self.emp_branch_var = tk.StringVar()
        self.emp_role_var = tk.StringVar()
        self.emp_year_var = tk.StringVar()
        self.emp_fn_var = tk.StringVar()
        self.emp_ln_var = tk.StringVar()
        self.emp_street_var = tk.StringVar()
        self.emp_city_var = tk.StringVar()
        self.emp_phone_var = tk.StringVar()
        self.emp_email_var = tk.StringVar()
        self.emp_status_var = tk.StringVar(value="")

        r1 = ttk.Frame(form)
        r1.pack(fill=X, pady=(0, 6))
        for lbl, var, w in [
            ("Emp ID (Update/Del):", self.emp_id_var, 13),
            ("Branch Code:", self.emp_branch_var, 10),
            ("Role:", self.emp_role_var, 16),
            ("Year Hired:", self.emp_year_var, 10),
            ("First Name:", self.emp_fn_var, 15),
            ("Last Name:", self.emp_ln_var, 15),
        ]:
            ttk.Label(r1, text=lbl).pack(side=LEFT, padx=(0, 4))
            ttk.Entry(r1, textvariable=var, width=w).pack(side=LEFT, padx=(0, 10))

        r2 = ttk.Frame(form)
        r2.pack(fill=X, pady=(0, 8))
        for lbl, var, w in [
            ("Street:", self.emp_street_var, 18),
            ("City:", self.emp_city_var, 14),
            ("Phone:", self.emp_phone_var, 14),
            ("Email:", self.emp_email_var, 20),
        ]:
            ttk.Label(r2, text=lbl).pack(side=LEFT, padx=(0, 4))
            ttk.Entry(r2, textvariable=var, width=w).pack(side=LEFT, padx=(0, 10))

        ttk.Label(r2, text="Status:").pack(side=LEFT, padx=(0, 4))
        ttk.Combobox(
            r2,
            textvariable=self.emp_status_var,
            values=["", "active", "on leave", "resigned"],
            width=12,
            state="readonly",
        ).pack(side=LEFT)

        btns = ttk.Frame(form)
        btns.pack(fill=X)
        ttk.Button(btns, text="Add Employee", bootstyle="success", command=self.add_employee_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Update Employee", bootstyle="warning", command=self.update_employee_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Delete Employee", bootstyle="danger", command=self.delete_employee_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Clear Form", bootstyle="secondary-outline", command=self.clear_employee_form).pack(
            side=RIGHT
        )

    def clear_employee_form(self):
        for v in (
            self.emp_id_var,
            self.emp_branch_var,
            self.emp_role_var,
            self.emp_year_var,
            self.emp_fn_var,
            self.emp_ln_var,
            self.emp_street_var,
            self.emp_city_var,
            self.emp_phone_var,
            self.emp_email_var,
        ):
            v.set("")
        self.emp_status_var.set("")

    def preview_selected_employee(self):
        sel = self.employee_tree.selection()
        if not sel:
            self.show_error("Selection Required", "Select an employee row in the table first.")
            return
        vals = self.employee_tree.item(sel[0], "values")
        self.emp_id_var.set(vals[0])
        self.emp_fn_var.set(vals[1])
        self.emp_ln_var.set(vals[2])
        self.emp_role_var.set(vals[3])
        self.emp_year_var.set(vals[4])
        self.emp_street_var.set(vals[5])
        self.emp_city_var.set(vals[6])
        self.emp_phone_var.set(vals[7])
        self.emp_email_var.set(vals[8])
        self.emp_status_var.set(vals[9])
        self.emp_branch_var.set(vals[10])
        self.set_status(f"Loaded employee '{vals[0]}' into form.")

    def load_employees(self):
        if not self.get_admin_pk():
            return
        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT * FROM employee ORDER BY employeeID;")
            rows = cursor.fetchall()
            self.populate_tree(self.employee_tree, rows)
            self.set_status(f"Loaded {len(rows)} employee record(s).")
        except Error as e:
            self.show_error("Query Error", f"Error while viewing employees: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def filter_employees_year(self):
        if not self.get_admin_pk():
            return
        yr_raw = self.emp_search_var.get().strip()
        try:
            yr = int(yr_raw)
        except ValueError:
            self.show_error("Validation Error", "Enter a valid numeric Year Hired (YYYY).")
            return
        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute(
                "SELECT * FROM employee WHERE yearHired = %s ORDER BY employeeID;",
                (yr,),
            )
            rows = cursor.fetchall()
            self.populate_tree(self.employee_tree, rows)
            self.set_status(f"Found {len(rows)} employee(s) hired in {yr}.")
        except Error as e:
            self.show_error("Query Error", f"Error while filtering employees: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def search_employee_id(self):
        if not self.get_admin_pk():
            return
        emp_id = self.emp_search_var.get().strip().upper()
        if not emp_id:
            self.show_error("Validation Error", "Enter an Employee ID.")
            return
        row = fetch_record("employee", "employeeID", emp_id)
        if not row:
            self.show_error("Not Found", f"'{emp_id}' does not exist. Perhaps a typo?")
            return
        self.populate_tree(self.employee_tree, [row])
        self.set_status(f"Displayed employee '{emp_id}'.")

    def add_employee_gui(self):
        if not self.get_admin_pk():
            return
        branch_c = self.emp_branch_var.get().strip().upper()
        role = self.emp_role_var.get().strip()
        yr_raw = self.emp_year_var.get().strip()
        fn = self.emp_fn_var.get().strip()
        ln = self.emp_ln_var.get().strip()
        street = self.emp_street_var.get().strip()
        city = self.emp_city_var.get().strip()
        phone = self.emp_phone_var.get().strip()
        email = self.emp_email_var.get().strip()

        if not all([branch_c, role, yr_raw, fn, ln, street, city, phone, email]):
            self.show_error("Validation Error", "All employee fields are required.")
            return
        if not validate_mobile(phone):
            self.show_error("Validation Error", "Employee mobile number must be 11 digits.")
            return
        if not validate_email(email):
            self.show_error(
                "Validation Error",
                "Email must end with @gmail.com, @yahoo.com, or @outlook.com.",
            )
            return
        try:
            yr = int(yr_raw)
        except ValueError:
            self.show_error("Validation Error", "Year hired must be a valid integer.")
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            if not record_exists(cursor, "branch", "branchCode", branch_c):
                self.show_error("Not Found", f"Branch '{branch_c}' does not exist.")
                return
            emp_id = generate_employee_id(cursor)
            query = """
                INSERT INTO employee (
                    employeeID, firstName, lastName, empRole, yearHired,
                    empStreetAddress, empCity, empMobileNumber, empEmail,
                    activityStatus, workingAtBranch
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """
            cursor.execute(
                query,
                (emp_id, fn, ln, role, yr, street, city, phone, email.lower(), "active", branch_c),
            )
            conn.commit()
            self.load_employees()
            self.clear_employee_form()
            self.show_info("Success", f"Hired {fn} {ln} with ID '{emp_id}' at branch '{branch_c}'.")
        except Exception as e:
            self.show_error("Database Error", f"Error while adding employee: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def update_employee_gui(self):
        if not self.get_admin_pk():
            return
        emp_id = self.emp_id_var.get().strip().upper()
        if not emp_id:
            self.show_error("Validation Error", "Target Employee ID is required for update.")
            return
        if not fetch_record("employee", "employeeID", emp_id):
            self.show_error("Not Found", f"Employee ID '{emp_id}' does not exist.")
            return

        raw_status = self.emp_status_var.get().strip()
        new_status = raw_status.lower() if raw_status else None
        new_role = self.emp_role_var.get().strip() or None
        new_street = self.emp_street_var.get().strip() or None
        new_city = self.emp_city_var.get().strip() or None
        new_email = self.emp_email_var.get().strip() or None
        new_phone = self.emp_phone_var.get().strip() or None
        new_branch = self.emp_branch_var.get().strip().upper() or None

        if new_phone is not None and not validate_mobile(new_phone):
            self.show_error("Validation Error", "Updated mobile number must be 11 digits.")
            return
        if new_email is not None and not validate_email(new_email):
            self.show_error(
                "Validation Error",
                "Updated email must end with @gmail.com, @yahoo.com, or @outlook.com.",
            )
            return
        if new_status is not None and new_status not in ("active", "on leave", "resigned"):
            self.show_error(
                "Validation Error",
                "Invalid activity status. Use 'active', 'on leave', or 'resigned'.",
            )
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            updates = []
            values = []
            if new_status is not None:
                updates.append("activityStatus = %s")
                values.append(new_status)
            if new_role is not None:
                updates.append("empRole = %s")
                values.append(new_role)
            if new_street is not None:
                updates.append("empStreetAddress = %s")
                values.append(new_street)
            if new_city is not None:
                updates.append("empCity = %s")
                values.append(new_city)
            if new_email is not None:
                updates.append("empEmail = %s")
                values.append(new_email.lower())
            if new_phone is not None:
                updates.append("empMobileNumber = %s")
                values.append(new_phone)
            if new_branch is not None:
                if not record_exists(cursor, "branch", "branchCode", new_branch):
                    self.show_error("Not Found", f"Branch '{new_branch}' does not exist.")
                    return
                updates.append("workingAtBranch = %s")
                values.append(new_branch)

            if not updates:
                self.show_error("No Updates", "No updated fields provided.")
                return

            values.append(emp_id)
            query = f"UPDATE employee SET {', '.join(updates)} WHERE employeeID = %s;"
            cursor.execute(query, tuple(values))
            conn.commit()
            self.load_employees()
            self.show_info("Success", f"Successfully updated employee '{emp_id}'.")
        except Error as e:
            self.show_error("Database Error", f"Error while updating employee: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def delete_employee_gui(self):
        if not self.get_admin_pk():
            return
        emp_id = self.emp_id_var.get().strip().upper()
        if not emp_id:
            self.show_error("Validation Error", "Target Employee ID is required for deletion.")
            return
        row = fetch_record("employee", "employeeID", emp_id)
        if not row:
            self.show_error("Not Found", f"Employee ID '{emp_id}' does not exist.")
            return

        summary = " | ".join(f"{h}: {v}" for h, v in zip(EMPLOYEE_HEADERS, row))
        if not messagebox.askyesno("Confirm Delete", f"Delete employee '{emp_id}'?\n\n{summary}"):
            self.set_status("Employee deletion cancelled.")
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM employee WHERE employeeID = %s;", (emp_id,))
            conn.commit()
            self.load_employees()
            self.clear_employee_form()
            self.show_info("Deleted", f"Successfully deleted employee '{emp_id}'.")
        except Error as e:
            self.show_error("Database Error", f"Error while deleting employee: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()



    # =================================================================
    # 3. CUSTOMERS TAB (EMPLOYEE)
    # =================================================================

    def build_customer_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Customers")

        top = ttk.Frame(tab, padding=(10, 8, 10, 0))
        top.pack(fill=X)

        ttk.Label(top, text="Customer ID:").pack(side=LEFT, padx=(0, 6))
        self.cust_search_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.cust_search_var, width=18).pack(side=LEFT, padx=(0, 6))

        ttk.Button(top, text="Load All", bootstyle="primary", command=self.load_customers).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(
            top, text="Filter 'due'", bootstyle="info-outline", command=self.filter_customers_due
        ).pack(side=LEFT, padx=(0, 6))
        ttk.Button(
            top, text="Search ID", bootstyle="info-outline", command=self.search_customer_id
        ).pack(side=LEFT, padx=(0, 6))
        ttk.Button(
            top, text="Load Selected", bootstyle="secondary-outline", command=self.preview_selected_customer
        ).pack(side=LEFT)

        self.customer_tree = self.create_table(tab, CUSTOMER_HEADERS, height=9)

        form = ttk.Labelframe(tab, text="Add / Update / Delete Customer (Employee)", padding=10)
        form.pack(fill=X, padx=10, pady=(0, 10))

        self.cust_id_var = tk.StringVar()
        self.cust_branch_var = tk.StringVar()
        self.cust_fn_var = tk.StringVar()
        self.cust_ln_var = tk.StringVar()
        self.cust_street_var = tk.StringVar()
        self.cust_city_var = tk.StringVar()
        self.cust_phone_var = tk.StringVar()
        self.cust_email_var = tk.StringVar()
        self.cust_status_var = tk.StringVar(value="")

        r1 = ttk.Frame(form)
        r1.pack(fill=X, pady=(0, 6))
        for lbl, var, w in [
            ("Cust ID (Update/Del):", self.cust_id_var, 13),
            ("Branch Code:", self.cust_branch_var, 10),
            ("First Name:", self.cust_fn_var, 16),
            ("Last Name:", self.cust_ln_var, 16),
            ("Phone:", self.cust_phone_var, 15),
        ]:
            ttk.Label(r1, text=lbl).pack(side=LEFT, padx=(0, 4))
            ttk.Entry(r1, textvariable=var, width=w).pack(side=LEFT, padx=(0, 10))

        r2 = ttk.Frame(form)
        r2.pack(fill=X, pady=(0, 8))
        for lbl, var, w in [
            ("Street:", self.cust_street_var, 20),
            ("City:", self.cust_city_var, 16),
            ("Email:", self.cust_email_var, 22),
        ]:
            ttk.Label(r2, text=lbl).pack(side=LEFT, padx=(0, 4))
            ttk.Entry(r2, textvariable=var, width=w).pack(side=LEFT, padx=(0, 10))

        ttk.Label(r2, text="Status:").pack(side=LEFT, padx=(0, 4))
        ttk.Combobox(
            r2,
            textvariable=self.cust_status_var,
            values=["", "active", "due", "expired"],
            width=12,
            state="readonly",
        ).pack(side=LEFT)

        btns = ttk.Frame(form)
        btns.pack(fill=X)
        ttk.Button(btns, text="Add Customer", bootstyle="success", command=self.add_customer_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Update Customer", bootstyle="warning", command=self.update_customer_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Delete Customer", bootstyle="danger", command=self.delete_customer_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Clear Form", bootstyle="secondary-outline", command=self.clear_customer_form).pack(
            side=RIGHT
        )

    def clear_customer_form(self):
        for v in (
            self.cust_id_var,
            self.cust_branch_var,
            self.cust_fn_var,
            self.cust_ln_var,
            self.cust_street_var,
            self.cust_city_var,
            self.cust_phone_var,
            self.cust_email_var,
        ):
            v.set("")
        self.cust_status_var.set("")

    def preview_selected_customer(self):
        sel = self.customer_tree.selection()
        if not sel:
            self.show_error("Selection Required", "Select a customer row in the table first.")
            return
        vals = self.customer_tree.item(sel[0], "values")
        self.cust_id_var.set(vals[0])
        self.cust_fn_var.set(vals[1])
        self.cust_ln_var.set(vals[2])
        self.cust_street_var.set(vals[3])
        self.cust_city_var.set(vals[4])
        self.cust_phone_var.set(vals[5])
        self.cust_email_var.set(vals[6])
        self.cust_status_var.set(vals[8])
        self.cust_branch_var.set(vals[9])
        self.set_status(f"Loaded customer '{vals[0]}' into form.")

    def load_customers(self):
        if not self.get_emp_pk():
            return
        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT * FROM customer ORDER BY customerID;")
            rows = cursor.fetchall()
            self.populate_tree(self.customer_tree, rows)
            self.set_status(f"Loaded {len(rows)} customer record(s).")
        except Error as e:
            self.show_error("Query Error", f"Error while viewing customers: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def filter_customers_due(self):
        if not self.get_emp_pk():
            return
        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT * FROM customer WHERE membershipStatus = 'due' ORDER BY customerID;")
            rows = cursor.fetchall()
            self.populate_tree(self.customer_tree, rows)
            self.set_status(f"Found {len(rows)} customer(s) with 'due' status.")
        except Error as e:
            self.show_error("Query Error", f"Error while filtering customers: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def search_customer_id(self):
        if not self.get_emp_pk():
            return
        cust_id = self.cust_search_var.get().strip().upper()
        if not cust_id:
            self.show_error("Validation Error", "Enter a Customer ID.")
            return
        row = fetch_record("customer", "customerID", cust_id)
        if not row:
            self.show_error("Not Found", f"'{cust_id}' does not exist. Perhaps a typo?")
            return
        self.populate_tree(self.customer_tree, [row])
        self.set_status(f"Displayed customer '{cust_id}'.")

    def add_customer_gui(self):
        if not self.get_emp_pk():
            return
        b_code = self.cust_branch_var.get().strip().upper()
        fn = self.cust_fn_var.get().strip()
        ln = self.cust_ln_var.get().strip()
        street = self.cust_street_var.get().strip()
        city = self.cust_city_var.get().strip()
        phone = self.cust_phone_var.get().strip()
        email = self.cust_email_var.get().strip()

        if not all([b_code, fn, ln, street, city, phone, email]):
            self.show_error("Validation Error", "All customer fields are required.")
            return
        if not validate_mobile(phone):
            self.show_error("Validation Error", "Customer mobile number must be 11 digits.")
            return
        if not validate_email(email):
            self.show_error(
                "Validation Error",
                "Email must end with @gmail.com, @yahoo.com, or @outlook.com.",
            )
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            if not record_exists(cursor, "branch", "branchCode", b_code):
                self.show_error("Not Found", f"Branch '{b_code}' does not exist.")
                return
            cust_id = generate_customer_id(cursor)
            date_joined = date.today().strftime("%Y-%m-%d")
            query = """
                INSERT INTO customer (
                    customerID, firstName, lastName, custStreetAddress, custCity,
                    custMobileNumber, custEmail, dateJoined, membershipStatus, registeredAtBranch
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """
            cursor.execute(
                query,
                (cust_id, fn, ln, street, city, phone, email.lower(), date_joined, "active", b_code),
            )
            conn.commit()
            self.load_customers()
            self.clear_customer_form()
            self.show_info("Success", f"Registered customer {fn} {ln} with ID '{cust_id}'.")
        except Exception as e:
            self.show_error("Database Error", f"Error while adding customer: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def update_customer_gui(self):
        if not self.get_emp_pk():
            return
        cust_id = self.cust_id_var.get().strip().upper()
        if not cust_id:
            self.show_error("Validation Error", "Target Customer ID is required for update.")
            return
        if not fetch_record("customer", "customerID", cust_id):
            self.show_error("Not Found", f"Customer ID '{cust_id}' does not exist.")
            return

        raw_status = self.cust_status_var.get().strip()
        new_status = raw_status.lower() if raw_status else None
        new_street = self.cust_street_var.get().strip() or None
        new_city = self.cust_city_var.get().strip() or None
        new_email = self.cust_email_var.get().strip() or None
        new_phone = self.cust_phone_var.get().strip() or None

        if new_phone is not None and not validate_mobile(new_phone):
            self.show_error("Validation Error", "Updated mobile number must be 11 digits.")
            return
        if new_email is not None and not validate_email(new_email):
            self.show_error(
                "Validation Error",
                "Updated email must end with @gmail.com, @yahoo.com, or @outlook.com.",
            )
            return
        if new_status is not None and new_status not in ("active", "due", "expired"):
            self.show_error(
                "Validation Error",
                "Invalid membership status. Use 'active', 'due', or 'expired'.",
            )
            return

        updates = []
        values = []
        if new_status is not None:
            updates.append("membershipStatus = %s")
            values.append(new_status)
        if new_street is not None:
            updates.append("custStreetAddress = %s")
            values.append(new_street)
        if new_city is not None:
            updates.append("custCity = %s")
            values.append(new_city)
        if new_email is not None:
            updates.append("custEmail = %s")
            values.append(new_email.lower())
        if new_phone is not None:
            updates.append("custMobileNumber = %s")
            values.append(new_phone)

        if not updates:
            self.show_error("No Updates", "No updated fields provided.")
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            values.append(cust_id)
            query = f"UPDATE customer SET {', '.join(updates)} WHERE customerID = %s;"
            cursor.execute(query, tuple(values))
            conn.commit()
            self.load_customers()
            self.show_info("Success", f"Successfully updated customer '{cust_id}'.")
        except Error as e:
            self.show_error("Database Error", f"Error while updating customer: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def delete_customer_gui(self):
        if not self.get_emp_pk():
            return
        cust_id = self.cust_id_var.get().strip().upper()
        if not cust_id:
            self.show_error("Validation Error", "Target Customer ID is required for deletion.")
            return
        row = fetch_record("customer", "customerID", cust_id)
        if not row:
            self.show_error("Not Found", f"Customer ID '{cust_id}' does not exist.")
            return

        summary = " | ".join(f"{h}: {v}" for h, v in zip(CUSTOMER_HEADERS, row))
        if not messagebox.askyesno("Confirm Delete", f"Delete customer '{cust_id}'?\n\n{summary}"):
            self.set_status("Customer deletion cancelled.")
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM customer WHERE customerID = %s;", (cust_id,))
            conn.commit()
            self.load_customers()
            self.clear_customer_form()
            self.show_info("Deleted", f"Successfully deleted customer '{cust_id}'.")
        except Error as e:
            self.show_error("Database Error", f"Error while deleting customer: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()



    # =================================================================
    # 4. LAUNDRY ORDERS TAB (EMPLOYEE)
    # =================================================================

    def build_order_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Laundry Orders")

        top = ttk.Frame(tab, padding=(10, 8, 10, 0))
        top.pack(fill=X)

        ttk.Label(top, text="Order ID:").pack(side=LEFT, padx=(0, 6))
        self.ord_search_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.ord_search_var, width=15).pack(side=LEFT, padx=(0, 8))

        ttk.Label(top, text="Service Filter:").pack(side=LEFT, padx=(0, 6))
        self.ord_filter_service_var = tk.StringVar(value="")
        ttk.Combobox(
            top,
            textvariable=self.ord_filter_service_var,
            values=["", "dry", "wash", "wash & dry"],
            width=12,
            state="readonly",
        ).pack(side=LEFT, padx=(0, 8))

        ttk.Button(top, text="Load All", bootstyle="primary", command=self.load_orders).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(
            top, text="Filter Service", bootstyle="info-outline", command=self.filter_orders_service
        ).pack(side=LEFT, padx=(0, 6))
        ttk.Button(
            top, text="Search Order", bootstyle="info-outline", command=self.search_order_id
        ).pack(side=LEFT, padx=(0, 6))
        ttk.Button(
            top, text="Load Selected", bootstyle="secondary-outline", command=self.preview_selected_order
        ).pack(side=LEFT)

        self.order_tree = self.create_table(tab, ORDER_HEADERS, height=9)

        form = ttk.Labelframe(tab, text="Add / Update Status / Delete Laundry Order (Employee)", padding=10)
        form.pack(fill=X, padx=10, pady=(0, 10))

        self.ord_id_var = tk.StringVar()
        self.ord_branch_var = tk.StringVar()
        self.ord_cust_var = tk.StringVar()
        self.ord_service_var = tk.StringVar(value="wash")
        self.ord_weight_var = tk.StringVar()
        self.ord_status_var = tk.StringVar(value="processing")

        r1 = ttk.Frame(form)
        r1.pack(fill=X, pady=(0, 8))
        ttk.Label(r1, text="Order ID (Upd/Del):").pack(side=LEFT, padx=(0, 4))
        ttk.Entry(r1, textvariable=self.ord_id_var, width=12).pack(side=LEFT, padx=(0, 10))

        ttk.Label(r1, text="Branch:").pack(side=LEFT, padx=(0, 4))
        ttk.Entry(r1, textvariable=self.ord_branch_var, width=10).pack(side=LEFT, padx=(0, 10))

        ttk.Label(r1, text="Customer ID:").pack(side=LEFT, padx=(0, 4))
        ttk.Entry(r1, textvariable=self.ord_cust_var, width=12).pack(side=LEFT, padx=(0, 10))

        ttk.Label(r1, text="Service:").pack(side=LEFT, padx=(0, 4))
        ttk.Combobox(
            r1,
            textvariable=self.ord_service_var,
            values=list(SERVICE_RATES.keys()),
            width=12,
            state="readonly",
        ).pack(side=LEFT, padx=(0, 10))

        ttk.Label(r1, text="Weight (kg):").pack(side=LEFT, padx=(0, 4))
        ttk.Entry(r1, textvariable=self.ord_weight_var, width=10).pack(side=LEFT, padx=(0, 10))

        ttk.Label(r1, text="Status:").pack(side=LEFT, padx=(0, 4))
        ttk.Combobox(
            r1,
            textvariable=self.ord_status_var,
            values=["processing", "done"],
            width=12,
            state="readonly",
        ).pack(side=LEFT)

        btns = ttk.Frame(form)
        btns.pack(fill=X)
        ttk.Button(btns, text="Add Order", bootstyle="success", command=self.add_order_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Update Status", bootstyle="warning", command=self.update_order_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Delete Order", bootstyle="danger", command=self.delete_order_gui).pack(
            side=LEFT, padx=(0, 6)
        )
        ttk.Button(btns, text="Clear Form", bootstyle="secondary-outline", command=self.clear_order_form).pack(
            side=RIGHT
        )

    def clear_order_form(self):
        for v in (
            self.ord_id_var,
            self.ord_branch_var,
            self.ord_cust_var,
            self.ord_weight_var,
        ):
            v.set("")
        self.ord_service_var.set("wash")
        self.ord_status_var.set("processing")

    def preview_selected_order(self):
        sel = self.order_tree.selection()
        if not sel:
            self.show_error("Selection Required", "Select an order row in the table first.")
            return
        vals = self.order_tree.item(sel[0], "values")
        self.ord_id_var.set(vals[0])
        self.ord_cust_var.set(vals[1])
        self.ord_branch_var.set(vals[2])
        self.ord_service_var.set(vals[3])
        self.ord_weight_var.set(vals[4])
        self.ord_status_var.set(vals[7])
        self.set_status(f"Loaded order '{vals[0]}' into form.")

    def load_orders(self):
        if not self.get_emp_pk():
            return
        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT * FROM laundryOrder ORDER BY orderID;")
            rows = cursor.fetchall()
            self.populate_tree(self.order_tree, rows)
            self.set_status(f"Loaded {len(rows)} laundry order(s).")
        except Error as e:
            self.show_error("Query Error", f"Error while viewing orders: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def filter_orders_service(self):
        if not self.get_emp_pk():
            return
        service = self.ord_filter_service_var.get().strip().lower()
        if service not in SERVICE_RATES:
            self.show_error(
                "Validation Error",
                "Select a service filter ('dry', 'wash', or 'wash & dry').",
            )
            return
        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute(
                "SELECT * FROM laundryOrder WHERE serviceType = %s ORDER BY orderID;",
                (service,),
            )
            rows = cursor.fetchall()
            self.populate_tree(self.order_tree, rows)
            self.set_status(f"Found {len(rows)} order(s) with service '{service}'.")
        except Error as e:
            self.show_error("Query Error", f"Error while filtering orders: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def search_order_id(self):
        if not self.get_emp_pk():
            return
        o_id = self.ord_search_var.get().strip().upper()
        if not o_id:
            self.show_error("Validation Error", "Enter an Order ID.")
            return
        row = fetch_record("laundryOrder", "orderID", o_id)
        if not row:
            self.show_error("Not Found", f"'{o_id}' does not exist. Perhaps a typo?")
            return
        self.populate_tree(self.order_tree, [row])
        self.set_status(f"Displayed order '{o_id}'.")

    def add_order_gui(self):
        if not self.get_emp_pk():
            return
        b_code = self.ord_branch_var.get().strip().upper()
        c_id = self.ord_cust_var.get().strip().upper()
        service = self.ord_service_var.get().strip().lower()
        wt_raw = self.ord_weight_var.get().strip()

        if service not in SERVICE_RATES:
            self.show_error(
                "Validation Error",
                "Service type must be 'dry', 'wash', or 'wash & dry'.",
            )
            return
        try:
            weight = float(wt_raw)
            if weight <= 0:
                self.show_error("Validation Error", "Weight in KG must be greater than 0.")
                return
        except ValueError:
            self.show_error("Validation Error", "Weight in KG must be a valid number.")
            return

        if not b_code or not c_id:
            self.show_error("Validation Error", "Branch Code and Customer ID are required.")
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            if not record_exists(cursor, "branch", "branchCode", b_code):
                self.show_error("Not Found", f"Branch '{b_code}' does not exist.")
                return
            if not record_exists(cursor, "customer", "customerID", c_id):
                self.show_error("Not Found", f"Customer ID '{c_id}' does not exist.")
                return

            order_id = generate_order_id(cursor)
            total_amount = round(weight * SERVICE_RATES[service], 2)
            order_date = date.today().strftime("%Y-%m-%d")
            order_status = "processing"

            query = """
                INSERT INTO laundryOrder (
                    orderID, customerID, branchCode, serviceType,
                    weightInKg, orderDate, totalAmount, orderStatus
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
            """
            cursor.execute(
                query,
                (order_id, c_id, b_code, service, weight, order_date, total_amount, order_status),
            )
            conn.commit()
            self.load_orders()
            self.clear_order_form()
            self.show_info(
                "Success",
                f"Created order '{order_id}' ({service}, {weight} kg) -> PHP {total_amount:.2f}.",
            )
        except Error as e:
            self.show_error("Database Error", f"Error while adding laundry order: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def update_order_gui(self):
        if not self.get_emp_pk():
            return
        o_id = self.ord_id_var.get().strip().upper()
        new_status = self.ord_status_var.get().strip().lower()
        if not o_id:
            self.show_error("Validation Error", "Target Order ID is required for update.")
            return
        if new_status not in ("processing", "done"):
            self.show_error("Validation Error", "Invalid order status. Use 'processing' or 'done'.")
            return
        if not fetch_record("laundryOrder", "orderID", o_id):
            self.show_error("Not Found", f"Order ID '{o_id}' does not exist.")
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute(
                "UPDATE laundryOrder SET orderStatus = %s WHERE orderID = %s;",
                (new_status, o_id),
            )
            conn.commit()
            self.load_orders()
            self.show_info("Success", f"Updated order '{o_id}' status to '{new_status}'.")
        except Error as e:
            self.show_error("Database Error", f"Error while updating laundry order: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()

    def delete_order_gui(self):
        if not self.get_emp_pk():
            return
        o_id = self.ord_id_var.get().strip().upper()
        if not o_id:
            self.show_error("Validation Error", "Target Order ID is required for deletion.")
            return
        row = fetch_record("laundryOrder", "orderID", o_id)
        if not row:
            self.show_error("Not Found", f"Order ID '{o_id}' does not exist.")
            return

        summary = " | ".join(f"{h}: {v}" for h, v in zip(ORDER_HEADERS, row))
        if not messagebox.askyesno("Confirm Delete", f"Delete order '{o_id}'?\n\n{summary}"):
            self.set_status("Order deletion cancelled.")
            return

        conn = create_connection()
        if not conn:
            self.show_error("Database Error", "Could not connect to database.")
            return
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM laundryOrder WHERE orderID = %s;", (o_id,))
            conn.commit()
            self.load_orders()
            self.clear_order_form()
            self.show_info("Deleted", f"Successfully deleted order '{o_id}'.")
        except Error as e:
            self.show_error("Database Error", f"Error while deleting laundry order: {e}")
        finally:
            cursor.close()
            if conn.is_connected():
                conn.close()



    #=============================
    # 5. REPORTS GENERATION
    #=============================

    def build_reports_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Reports")

        controls = ttk.Labelframe(
            tab,
            text="Report Parameters (Time Dimension Required)",
            padding=10,
        )
        controls.pack(fill=X, padx=10, pady=(10, 6))

        ttk.Label(controls, text="Report Type:").pack(side=LEFT, padx=(0, 6))
        self.report_type_var = tk.StringVar(value="Branch Revenue & Volume")
        ttk.Combobox(
            controls,
            textvariable=self.report_type_var,
            values=["Branch Revenue & Volume", "Customer Engagement"],
            width=25,
            state="readonly",
        ).pack(side=LEFT, padx=(0, 14))

        ttk.Label(controls, text="Year:").pack(side=LEFT, padx=(0, 6))
        self.report_year_var = tk.StringVar(value="2026")
        ttk.Combobox(
            controls,
            textvariable=self.report_year_var,
            values=["2024", "2025", "2026", "2027"],
            width=8,
            state="readonly",
        ).pack(side=LEFT, padx=(0, 14))

        ttk.Label(controls, text="Month:").pack(side=LEFT, padx=(0, 6))
        self.month_map = {
            "01 - January": 1,
            "02 - February": 2,
            "03 - March": 3,
            "04 - April": 4,
            "05 - May": 5,
            "06 - June": 6,
            "07 - July": 7,
            "08 - August": 8,
            "09 - September": 9,
            "10 - October": 10,
            "11 - November": 11,
            "12 - December": 12,
        }
        self.report_month_var = tk.StringVar(value="11 - November")
        ttk.Combobox(
            controls,
            textvariable=self.report_month_var,
            values=list(self.month_map.keys()),
            width=16,
            state="readonly",
        ).pack(side=LEFT, padx=(0, 14))

        ttk.Button(
            controls,
            text="Generate Report",
            bootstyle="primary",
            command=self.generate_report_gui,
        ).pack(side=LEFT)

        self.report_summary_var = tk.StringVar(
            value="Select a report type, year, and month, then click Generate Report."
        )
        ttk.Label(tab, textvariable=self.report_summary_var, padding=(12, 4)).pack(fill=X)

        self.report_tree = self.create_table(tab, BRANCH_REVENUE_REPORT_HEADERS, height=14)

    def configure_report_columns(self, headers):

        self.report_tree.configure(columns=headers)
        col_widths = {
            "Branch Code": 100,
            "Branch Name": 165,
            "City": 125,
            "Wash Orders": 105,
            "Dry Orders": 100,
            "Wash & Dry Orders": 145,
            "Total Orders": 105,
            "Total Weight (kg)": 140,
            "Total Revenue (PHP)": 160,
        }

        for col in headers:
            w = col_widths.get(col, 130)
            self.report_tree.heading(col, text=col)
            self.report_tree.column(col, width=w, minwidth=w, stretch=False, anchor="center")
        

    def generate_report_gui(self):
        report_choice = self.report_type_var.get().strip()
        year_str = self.report_year_var.get().strip()
        month_label = self.report_month_var.get().strip()

        if not year_str or month_label not in self.month_map:
            self.show_error("Validation Error", "Please select both a valid Year and Month.")
            return

        try:
            year = int(year_str)
            month = int(self.month_map[month_label])
        except (ValueError, TypeError):
            self.show_error("Validation Error", "Please select a valid Year and Month.")
            return

        if report_choice == "Branch Revenue & Volume":
            headers = BRANCH_REVENUE_REPORT_HEADERS
            label = "Branch Revenue & Volume Report"
            rows = get_branch_revenue_report(year, month)
        elif report_choice == "Customer Engagement":
            if not self.get_emp_pk():
                return
            headers = CUSTOMER_ENGAGEMENT_REPORT_HEADERS
            label = "Customer Engagement Report"
            rows = get_customer_engagement_report(year, month)
        else:
            self.show_error("Validation Error", "Unknown report type selected.")
            return

        if rows is None:
            self.show_error("Report Error", "Failed to generate report from database.")
            return

        rows = list(rows)
        self.configure_report_columns(headers)
        self.populate_tree(self.report_tree, rows)

        if not rows:
            summary = f"{label} ({month_label}, {year}): No matching records found for this period."
            self.report_summary_var.set(summary)
            self.set_status(summary)
            return

        if report_choice == "Branch Revenue & Volume":
            total_wash = sum(int(r[3] or 0) for r in rows)
            total_dry = sum(int(r[4] or 0) for r in rows)
            total_wash_dry = sum(int(r[5] or 0) for r in rows)
            total_orders = sum(int(r[6] or 0) for r in rows)
            total_kg = round(sum(float(r[7] or 0) for r in rows), 2)
            total_php = round(sum(float(r[8] or 0) for r in rows), 2)
            summary = (
                f"{label} ({month_label}, {year}) | Branches: {len(rows)} | "
                f"Wash: {total_wash} | Dry: {total_dry} | Wash & Dry: {total_wash_dry} | "
                f"Total Orders: {total_orders} | Weight: {total_kg:.2f} kg | Revenue: PHP {total_php:.2f}"
            )
        else:
            total_new = sum(int(r[3] or 0) for r in rows)
            summary = (
                f"{label} ({month_label}, {year}) | Branches: {len(rows)} | "
                f"New Customers: {total_new}"
            )

        self.report_summary_var.set(summary)
        self.set_status(summary)



if __name__ == "__main__":
    app_window = ttk.Window(title="Laundromat Database System", themename="flatly")
    LaundromatGUI(app_window)
    app_window.mainloop()