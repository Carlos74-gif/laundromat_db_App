import os
import random
from datetime import date
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv

load_dotenv("password.env")

ADMIN_PASSKEY = "WASHDABEST"
EMPLOYEE_PASSKEY = "EMP123"
ALLOWED_EMAIL_DOMAINS = ("@gmail.com", "@yahoo.com", "@outlook.com", "@laundromat.com")

SERVICE_RATES = {
    "dry": 35.0,
    "wash": 70.0,
    "wash & dry": 105.0,
}

# =====================================================================
# FUNCTION TO CANCEL AT ANY TIME
# =====================================================================
class CancelAction(Exception):
    """Raised when the user cancels the current CLI prompt or action."""
CANCEL_TOKEN = "/cancel"
def ask(prompt_text, allow_blank=False, upper=False):
    val = input(prompt_text).strip()
    if val.lower() == CANCEL_TOKEN:
        raise CancelAction
    if allow_blank and val == "":
        return None
    return val.upper() if upper else val


# =====================================================================
# CONNECTION & SHARED VALIDATION HELPERS
# =====================================================================

def create_connection():
    """Creates and returns a connection to the MySQL laundromat_db database."""
    try:
        connection = mysql.connector.connect(
            host="localhost",
            database="laundromat_db",
            user="root",
            password=os.getenv("LAUNDROMAT_DB_PASSWORD"),
        )
        if connection.is_connected():
            return connection
    except Error as e:
        print(f"Error while connecting to MySQL: {e}")
    return None


def validate_mobile(mobile):
    """Mobile number must be strictly 11 digits."""
    return isinstance(mobile, str) and mobile.isdigit() and len(mobile) == 11


def validate_email(email):
    """Email must end with @gmail.com, @yahoo.com, or @outlook.com."""
    return isinstance(email, str) and email.strip().lower().endswith(ALLOWED_EMAIL_DOMAINS)


def verify_passkey(provided_key, expected_key, role_label):
    """Verifies admin or employee passkey before privileged actions."""
    if provided_key != expected_key:
        print(f"Error: Invalid {role_label} passkey. Access denied.")
        return False
    return True


def prompt_valid_mobile(prompt_text="Mobile (11 digits): ", allow_blank=False):
    while True:
        val = ask(prompt_text, allow_blank = allow_blank)
        if allow_blank and val is None:
            return None
        if validate_mobile(val):
            return val
        print("Error: Mobile number must be 11 digits.")


def prompt_valid_email(prompt_text="Email (@gmail.com, @yahoo.com, @outlook.com): ", allow_blank=False):
    while True:
        val = ask(prompt_text, allow_blank = allow_blank)
        if allow_blank and val is None:
            return None
        if validate_email(val):
            return val
        print("Error: Email must end with @gmail.com, @yahoo.com, or @outlook.com.")


def record_exists(cursor, table_name, column_name, value):
    """Checks whether a record with the given column value exists."""
    query = f"SELECT 1 FROM {table_name} WHERE {column_name} = %s LIMIT 1;"
    cursor.execute(query, (value,))
    return cursor.fetchone() is not None


def fetch_record(table_name, column_name, record_id):
    """Returns a single row tuple if found, or None if not found / on connection error."""
    conn = create_connection()
    if not conn:
        print("Error: Could not connect to database.")
        return None
    cursor = conn.cursor()
    try:
        query = f"SELECT * FROM {table_name} WHERE {column_name} = %s LIMIT 1;"
        cursor.execute(query, (record_id,))
        return cursor.fetchone()
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def print_record_table(headers, row, title = "Current Record"):
    """Displays a single database row in an auto-sized ASCII table."""
    values = [str(v) for v in row]
    widths = [max(len(h), len(v)) for h, v in zip(headers, values)]

    def fmt_line(items):
        return "| " + " | ".join(item.ljust(w) for item, w in zip(items, widths)) + " |"

    border = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    print(f"\n{title}:")
    print(border)
    print(fmt_line(headers))
    print(border)
    print(fmt_line(values))
    print(border)


# =====================================================================
# ID GENERATORS
# =====================================================================

def generate_branch_code(cursor, manual_code=None):
    """Generates next branch code (e.g., B01, B02) or validates a manual code."""
    if manual_code:
        code = manual_code.strip().upper()
        if not code.startswith("B") or len(code) > 3 or not code[1:].isdigit():
            raise ValueError("Branch code must follow format like B01, B02 (max 3 chars).")
        return code

    cursor.execute("SELECT branchCode FROM branch ORDER BY branchCode DESC LIMIT 1;")
    row = cursor.fetchone()
    if not row or not row[0]:
        return "B01"

    last_code = row[0].strip().upper()
    num = int(last_code[1:]) + 1
    if num > 99:
        raise ValueError("Branch code limit B99 has already been reached!")
    return f"B{num:02d}"


def generate_customer_id(cursor):
    """Generates sequential customer ID from CS10000 to CS19999."""
    cursor.execute("SELECT customerID FROM customer ORDER BY customerID DESC LIMIT 1;")
    row = cursor.fetchone()
    if not row or not row[0]:
        return "CS10000"

    next_num = int(row[0][2:]) + 1
    if next_num > 19999:
        raise ValueError("Customer ID range CS10000-CS19999 has reached its limit.")
    return f"CS{next_num}"


def generate_employee_id(cursor):
    """Generates an 8-char ID: 'EMP' + 5 unique random digits (e.g., EMP12345)."""
    cursor.execute("SELECT employeeID FROM employee;")
    existing_ids = {r[0] for r in cursor.fetchall()}

    for _ in range(1000):
        candidate = f"EMP{random.randint(10000, 99999)}"
        if candidate not in existing_ids:
            return candidate

    raise RuntimeError("Unable to generate a unique 5-digit employee ID.")


def generate_order_id(cursor):
    """Generates next sequential order ID (e.g., OR1015)."""
    cursor.execute("SELECT orderID FROM laundryOrder ORDER BY orderID DESC LIMIT 1;")
    row = cursor.fetchone()
    if not row or not row[0]:
        return "OR1015"

    next_num = int(row[0][2:]) + 1
    return f"OR{next_num}"


# =====================================================================
# 1. BRANCH TABLE CRUD
# =====================================================================

def add_branch(
    admin_passkey,
    branch_name,
    mobile_number,
    email,
    street_address,
    city,
    branch_code=None,
):
    """Adds a branch (Admin only). Automated status: 'in operation'."""
    if not verify_passkey(admin_passkey, ADMIN_PASSKEY, "administrator"):
        return
    if not validate_mobile(mobile_number):
        print("Error: Branch mobile number must be 11 digits.")
        return
    if not validate_email(email):
        print("Error: Email must end with @gmail.com, @yahoo.com, or @outlook.com.")
        return

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        code = generate_branch_code(cursor, branch_code)
        if record_exists(cursor, "branch", "branchCode", code):
            print(f"Error: Branch code '{code}' already exists.")
            return

        status = "in operation"
        query = """
            INSERT INTO branch (
                branchCode, branchName, branchMobileNumber, branchEmail,
                streetAddress, city, branchStatus
            ) VALUES (%s, %s, %s, %s, %s, %s, %s);
        """
        values = (
            code,
            branch_name.strip(),
            mobile_number.strip(),
            email.strip().lower(),
            street_address.strip(),
            city.strip(),
            status,
        )
        cursor.execute(query, values)
        conn.commit()
        print(f"Successfully added branch '{branch_name}' ({code}) with status '{status}'.")
    except ValueError as ve:
        print(f"Validation Error: {ve}")
    except Error as e:
        print(f"Error while adding branch: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def view_branch_records(admin_passkey, search_term="ALL", city_filter=None):
    """Views branches (Admin only) by branchCode, 'ALL' (case-insensitive), or Philippine city."""
    if not verify_passkey(admin_passkey, ADMIN_PASSKEY, "administrator"):
        return

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        if city_filter:
            cursor.execute(
                "SELECT * FROM branch WHERE LOWER(city) = %s ORDER BY branchCode;",
                (city_filter.strip().lower(),),
            )
            rows = cursor.fetchall()
            print(f"\n--- Branches in City: {city_filter.strip()} ---")
        else:
            clean = search_term.strip()
            if clean.lower() == "all":
                cursor.execute("SELECT * FROM branch ORDER BY branchCode;")
                rows = cursor.fetchall()
                print("\n--- All Branch Records ---")
            else:
                code = clean.upper()
                cursor.execute("SELECT * FROM branch WHERE branchCode = %s;", (code,))
                rows = cursor.fetchall()
                if not rows:
                    print(f"Error: Branch '{code}' does not exist.")
                    return
                print(f"\n--- Branch Record: {code} ---")

        if not rows:
            print("No matching branch records found.")
        else:
            for r in rows:
                print(
                    f"Code: {r[0]} | Name: {r[1]} | Phone: {r[2]} | Email: {r[3]} | "
                    f"Address: {r[4]}, {r[5]} | Status: {r[6]}"
                )
        print("-" * 60)
    except Error as e:
        print(f"Error while viewing branches: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def update_branch(
    admin_passkey,
    branch_code,
    new_name=None,
    new_mobile=None,
    new_email=None,
    new_street=None,
    new_city=None,
    new_status=None,
):
    """Updates all editable fields of a branch called by branchCode (Admin only)."""
    if not verify_passkey(admin_passkey, ADMIN_PASSKEY, "administrator"):
        return
    if new_mobile is not None and not validate_mobile(new_mobile):
        print("Error: Updated mobile number must be 11 digits.")
        return
    if new_email is not None and not validate_email(new_email):
        print("Error: Updated email must end with @gmail.com, @yahoo.com, or @outlook.com.")
        return
    if new_status is not None:
        normalized_status = new_status.strip().lower()
        if normalized_status not in ("in operation", "permanently closed"):
            print("Error: Invalid branch status. Use 'in operation' or 'permanently closed'.")
            return
        new_status = normalized_status

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        code = branch_code.strip().upper()
        if not record_exists(cursor, "branch", "branchCode", code):
            print(f"Error: Branch '{code}' does not exist.")
            return

        updates = []
        values = []
        if new_name is not None:
            updates.append("branchName = %s")
            values.append(new_name.strip())
        if new_mobile is not None:
            updates.append("branchMobileNumber = %s")
            values.append(new_mobile.strip())
        if new_email is not None:
            updates.append("branchEmail = %s")
            values.append(new_email.strip().lower())
        if new_street is not None:
            updates.append("streetAddress = %s")
            values.append(new_street.strip())
        if new_city is not None:
            updates.append("city = %s")
            values.append(new_city.strip())
        if new_status is not None:
            updates.append("branchStatus = %s")
            values.append(new_status)

        if not updates:
            print("No updates provided.")
            return

        values.append(code)
        query = f"UPDATE branch SET {', '.join(updates)} WHERE branchCode = %s;"
        cursor.execute(query, tuple(values))
        conn.commit()
        print(f"Successfully updated branch '{code}'.")
    except Error as e:
        print(f"Error while updating branch: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def delete_branch(admin_passkey, branch_code):
    """Deletes a branch called by branchCode (Admin only)."""
    if not verify_passkey(admin_passkey, ADMIN_PASSKEY, "administrator"):
        return

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        code = branch_code.strip().upper()
        if not record_exists(cursor, "branch", "branchCode", code):
            print(f"Error: Branch '{code}' does not exist.")
            return

        cursor.execute("DELETE FROM branch WHERE branchCode = %s;", (code,))
        conn.commit()
        print(f"Successfully deleted branch '{code}'.")
    except Error as e:
        print(f"Error while deleting branch: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


# =====================================================================
# 2. EMPLOYEE TABLE CRUD
# =====================================================================

def add_employee(
    admin_passkey,
    working_at_branch,
    emp_role,
    year_hired,
    first_name,
    last_name,
    street_address,
    city,
    email,
    mobile_number,
):
    """Adds an employee (Admin only). Automated ID (EMP + 5 random digits) & status 'active'."""
    if not verify_passkey(admin_passkey, ADMIN_PASSKEY, "administrator"):
        return
    if not validate_mobile(mobile_number):
        print("Error: Employee mobile number must be 11 digits.")
        return
    if not validate_email(email):
        print("Error: Email must end with @gmail.com, @yahoo.com, or @outlook.com.")
        return

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        branch_code = working_at_branch.strip().upper()
        if not record_exists(cursor, "branch", "branchCode", branch_code):
            print(f"Error: Branch '{branch_code}' does not exist.")
            return

        emp_id = generate_employee_id(cursor)
        activity_status = "active"
        query = """
            INSERT INTO employee (
                employeeID, firstName, lastName, empRole, yearHired,
                empStreetAddress, empCity, empMobileNumber, empEmail,
                activityStatus, workingAtBranch
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        values = (
            emp_id,
            first_name.strip(),
            last_name.strip(),
            emp_role.strip(),
            int(year_hired),
            street_address.strip(),
            city.strip(),
            mobile_number.strip(),
            email.strip().lower(),
            activity_status,
            branch_code,
        )
        cursor.execute(query, values)
        conn.commit()
        print(f"Successfully hired {first_name} {last_name} with ID '{emp_id}' at branch '{branch_code}'.")
    except Exception as e:
        print(f"Error while adding employee: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def view_employee_records(admin_passkey, search_term="ALL", year_hired_filter=None):
    """Views employees (Admin only) by employeeID, 'ALL' (case-insensitive), or yearHired."""
    if not verify_passkey(admin_passkey, ADMIN_PASSKEY, "administrator"):
        return

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        if year_hired_filter is not None:
            cursor.execute(
                "SELECT * FROM employee WHERE yearHired = %s ORDER BY employeeID;",
                (int(year_hired_filter),),
            )
            rows = cursor.fetchall()
            print(f"\n--- Employees Hired in {int(year_hired_filter)} ---")
        else:
            clean = search_term.strip()
            if clean.lower() == "all":
                cursor.execute("SELECT * FROM employee ORDER BY employeeID;")
                rows = cursor.fetchall()
                print("\n--- All Employee Records ---")
            else:
                emp_id = clean.upper()
                cursor.execute("SELECT * FROM employee WHERE employeeID = %s;", (emp_id,))
                rows = cursor.fetchall()
                if not rows:
                    print(f"Error: Employee ID '{emp_id}' does not exist.")
                    return
                print(f"\n--- Employee Record: {emp_id} ---")

        if not rows:
            print("No matching employee records found.")
        else:
            for r in rows:
                print(
                    f"ID: {r[0]} | Name: {r[1]} {r[2]} | Role: {r[3]} | Hired: {r[4]} | "
                    f"Address: {r[5]}, {r[6]} | Phone: {r[7]} | Email: {r[8]} | "
                    f"Status: {r[9]} | Branch: {r[10]}"
                )
        print("-" * 60)
    except Error as e:
        print(f"Error while viewing employees: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def update_employee(
    admin_passkey,
    employee_id,
    new_activity_status=None,
    new_role=None,
    new_street=None,
    new_city=None,
    new_email=None,
    new_mobile=None,
    new_working_at_branch=None,
):
    """Updates employee fields called by employeeID (Admin only)."""
    if not verify_passkey(admin_passkey, ADMIN_PASSKEY, "administrator"):
        return
    if new_mobile is not None and not validate_mobile(new_mobile):
        print("Error: Updated mobile number must be 11 digits.")
        return
    if new_email is not None and not validate_email(new_email):
        print("Error: Updated email must end with @gmail.com, @yahoo.com, or @outlook.com.")
        return
    if new_activity_status is not None:
        normalized_status = new_activity_status.strip().lower()
        if normalized_status not in ("active", "on leave", "resigned"):
            print("Error: Invalid activity status. Use 'active', 'on leave', or 'resigned'.")
            return
        new_activity_status = normalized_status

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        emp_id = employee_id.strip().upper()
        if not record_exists(cursor, "employee", "employeeID", emp_id):
            print(f"Error: Employee ID '{emp_id}' does not exist.")
            return

        updates = []
        values = []
        if new_activity_status is not None:
            updates.append("activityStatus = %s")
            values.append(new_activity_status)
        if new_role is not None:
            updates.append("empRole = %s")
            values.append(new_role.strip())
        if new_street is not None:
            updates.append("empStreetAddress = %s")
            values.append(new_street.strip())
        if new_city is not None:
            updates.append("empCity = %s")
            values.append(new_city.strip())
        if new_email is not None:
            updates.append("empEmail = %s")
            values.append(new_email.strip().lower())
        if new_mobile is not None:
            updates.append("empMobileNumber = %s")
            values.append(new_mobile.strip())
        if new_working_at_branch is not None:
            branch_code = new_working_at_branch.strip().upper()
            if not record_exists(cursor, "branch", "branchCode", branch_code):
                print(f"Error: Branch '{branch_code}' does not exist.")
                return
            updates.append("workingAtBranch = %s")
            values.append(branch_code)

        if not updates:
            print("No updates provided.")
            return

        values.append(emp_id)
        query = f"UPDATE employee SET {', '.join(updates)} WHERE employeeID = %s;"
        cursor.execute(query, tuple(values))
        conn.commit()
        print(f"Successfully updated employee '{emp_id}'.")
    except Error as e:
        print(f"Error while updating employee: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()

def delete_employee(admin_passkey, employee_id):
    """Deletes an employee called by employeeID (Admin only)."""
    if not verify_passkey(admin_passkey, ADMIN_PASSKEY, "administrator"):
        return

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        emp_id = employee_id.strip().upper()
        if not record_exists(cursor, "employee", "employeeID", emp_id):
            print(f"Error: Employee ID '{emp_id}' does not exist.")
            return

        cursor.execute("DELETE FROM employee WHERE employeeID = %s;", (emp_id,))
        conn.commit()
        print(f"Successfully deleted employee '{emp_id}'.")
    except Error as e:
        print(f"Error while deleting employee: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


# =====================================================================
# 3. CUSTOMER TABLE CRUD
# =====================================================================

def add_customer(
    employee_passkey,
    registered_at_branch,
    first_name,
    last_name,
    street_address,
    city,
    mobile_number,
    email,
):
    """Adds a customer (Employee passkey required). Automated ID, dateJoined, and status 'active'."""
    if not verify_passkey(employee_passkey, EMPLOYEE_PASSKEY, "employee"):
        return
    if not validate_mobile(mobile_number):
        print("Error: Customer mobile number must be 11 digits.")
        return
    if not validate_email(email):
        print("Error: Email must end with @gmail.com, @yahoo.com, or @outlook.com.")
        return

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        branch_code = registered_at_branch.strip().upper()
        if not record_exists(cursor, "branch", "branchCode", branch_code):
            print(f"Error: Branch '{branch_code}' does not exist.")
            return

        cust_id = generate_customer_id(cursor)
        date_joined = date.today().strftime("%Y-%m-%d")
        status = "active"

        query = """
            INSERT INTO customer (
                customerID, firstName, lastName, custStreetAddress, custCity,
                custMobileNumber, custEmail, dateJoined, membershipStatus, registeredAtBranch
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        values = (
            cust_id,
            first_name.strip(),
            last_name.strip(),
            street_address.strip(),
            city.strip(),
            mobile_number.strip(),
            email.strip().lower(),
            date_joined,
            status,
            branch_code,
        )
        cursor.execute(query, values)
        conn.commit()
        print(f"Successfully registered customer {first_name} {last_name} with ID '{cust_id}'.")
    except Exception as e:
        print(f"Error while adding customer: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def view_customer_records(search_term="ALL"):
    """Views customers by customerID, 'ALL' (case-insensitive), or 'expired' status filter."""
    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        clean = search_term.strip()
        lower = clean.lower()

        if lower == "all":
            cursor.execute("SELECT * FROM customer ORDER BY customerID;")
            rows = cursor.fetchall()
            print("\n--- All Customer Records ---")
        elif lower == "expired":
            cursor.execute("SELECT * FROM customer WHERE membershipStatus = 'expired' ORDER BY customerID;")
            rows = cursor.fetchall()
            print("\n--- Customers with 'expired' Membership Status ---")
        else:
            cust_id = clean.upper()
            cursor.execute("SELECT * FROM customer WHERE customerID = %s;", (cust_id,))
            rows = cursor.fetchall()
            if not rows:
                print(f"Error: Customer ID '{cust_id}' does not exist.")
                return
            print(f"\n--- Customer Record: {cust_id} ---")

        if not rows:
            print("No matching customer records found.")
        else:
            for r in rows:
                print(
                    f"ID: {r[0]} | Name: {r[1]} {r[2]} | Address: {r[3]}, {r[4]} | "
                    f"Phone: {r[5]} | Email: {r[6]} | Joined: {r[7]} | Status: {r[8]} | Branch: {r[9]}"
                )
        print("-" * 60)
    except Error as e:
        print(f"Error while viewing customers: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def update_customer(
    customer_id,
    new_status=None,
    new_street=None,
    new_city=None,
    new_email=None,
    new_mobile=None,
):
    """Updates customer fields called by customerID."""
    if new_mobile is not None and not validate_mobile(new_mobile):
        print("Error: Updated mobile number must be 11 digits.")
        return
    if new_email is not None and not validate_email(new_email):
        print("Error: Updated email must end with @gmail.com, @yahoo.com, or @outlook.com.")
        return
    if new_status is not None:
        normalized_status = new_status.strip().lower()
        if normalized_status not in ("active", "expired"):
            print("Error: Invalid membership status. Use 'active', or 'expired'.")
            return
        new_status = normalized_status

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        cust_id = customer_id.strip().upper()
        if not record_exists(cursor, "customer", "customerID", cust_id):
            print(f"Error: Customer ID '{cust_id}' does not exist.")
            return

        updates = []
        values = []
        if new_status is not None:
            updates.append("membershipStatus = %s")
            values.append(new_status)
        if new_street is not None:
            updates.append("custStreetAddress = %s")
            values.append(new_street.strip())
        if new_city is not None:
            updates.append("custCity = %s")
            values.append(new_city.strip())
        if new_email is not None:
            updates.append("custEmail = %s")
            values.append(new_email.strip().lower())
        if new_mobile is not None:
            updates.append("custMobileNumber = %s")
            values.append(new_mobile.strip())

        if not updates:
            print("No updates provided.")
            return

        values.append(cust_id)
        query = f"UPDATE customer SET {', '.join(updates)} WHERE customerID = %s;"
        cursor.execute(query, tuple(values))
        conn.commit()
        print(f"Successfully updated customer '{cust_id}'.")
    except Error as e:
        print(f"Error while updating customer: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()

def delete_customer(customer_id):
    """Deletes a customer called by customerID."""
    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        cust_id = customer_id.strip().upper()
        if not record_exists(cursor, "customer", "customerID", cust_id):
            print(f"Error: Customer ID '{cust_id}' does not exist.")
            return

        cursor.execute("DELETE FROM customer WHERE customerID = %s;", (cust_id,))
        conn.commit()
        print(f"Successfully deleted customer '{cust_id}'.")
    except Error as e:
        print(f"Error while deleting customer: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


# =====================================================================
# 4. LAUNDRY ORDERS TABLE CRUD
# =====================================================================

def add_laundry_order(employee_passkey, branch_code, customer_id, service_type, weight_in_kg):
    """Adds a laundry order (Employee passkey required) with automated totalAmount, orderID, and status."""
    if not verify_passkey(employee_passkey, EMPLOYEE_PASSKEY, "employee"):
        return

    service = service_type.strip().lower()
    if service not in SERVICE_RATES:
        print("Error: Service type must be strictly one of: 'dry', 'wash', or 'wash & dry'.")
        return

    try:
        weight = float(weight_in_kg)
        if weight <= 0:
            print("Error: Weight in KG must be greater than 0.")
            return
    except (TypeError, ValueError):
        print("Error: Weight in KG must be a valid number.")
        return

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        b_code = branch_code.strip().upper()
        if not record_exists(cursor, "branch", "branchCode", b_code):
            print(f"Error: Branch '{b_code}' does not exist.")
            return

        c_id = customer_id.strip().upper()
        if not record_exists(cursor, "customer", "customerID", c_id):
            print(f"Error: Customer ID '{c_id}' does not exist.")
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
        values = (order_id, c_id, b_code, service, weight, order_date, total_amount, order_status)
        cursor.execute(query, values)
        conn.commit()
        print(
            f"Successfully created order '{order_id}' for customer '{c_id}' at branch '{b_code}' "
            f"({service}, {weight} kg) -> Total: PHP {total_amount:.2f} [{order_status}]."
        )
    except Error as e:
        print(f"Error while adding laundry order: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def view_laundry_orders(search_term="ALL", service_type_filter = None):
    """Views orders by orderID, 'ALL' (case-insensitive), or filtered by serviceType."""
    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        if service_type_filter is not None:
            service = service_type_filter.strip().lower()
            if service not in SERVICE_RATES:
                print("Error: Invalid service type filter. Use 'dry', 'wash', or 'wash & dry'.")
                return
            cursor.execute(
                "SELECT * FROM laundryOrder WHERE serviceType = %s ORDER BY orderID;",
                (service,),
            )
            rows = cursor.fetchall()
            print(f"\n--- Laundry Orders with Service Type: '{service}' ---")
        else:
            clean = search_term.strip()
            if clean.lower() == "all":
                cursor.execute("SELECT * FROM laundryOrder ORDER BY orderID;")
                rows = cursor.fetchall()
                print("\n--- All Laundry Order Records ---")
            else:
                o_id = clean.upper()
                cursor.execute("SELECT * FROM laundryOrder WHERE orderID = %s;", (o_id,))
                rows = cursor.fetchall()
                if not rows:
                    print(f"Error: Order ID '{o_id}' does not exist.")
                    return
                print(f"\n--- Laundry Order Record: {o_id} ---")

        if not rows:
            print("No matching laundry order records found.")
        else:
            for r in rows:
                print(
                    f"Order ID: {r[0]} | Customer: {r[1]} | Branch: {r[2]} | Service: {r[3]} | "
                    f"Weight: {r[4]} kg | Date: {r[5]} | Total: PHP {r[6]} | Status: {r[7]}"
                )
        print("-" * 60)
    except Error as e:
        print(f"Error while viewing laundry orders: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def update_laundry_order(order_id, new_status):
    """Updates order status called by orderID."""
    normalized_status = new_status.strip().lower()
    if normalized_status not in ("processing", "done"):
        print("Error: Invalid order status. Use 'processing' or 'done'.")
        return

    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        o_id = order_id.strip().upper()
        if not record_exists(cursor, "laundryOrder", "orderID", o_id):
            print(f"Error: Order ID '{o_id}' does not exist.")
            return

        cursor.execute("UPDATE laundryOrder SET orderStatus = %s WHERE orderID = %s;", (normalized_status, o_id))
        conn.commit()
        print(f"Successfully updated order '{o_id}' status to '{normalized_status}'.")
    except Error as e:
        print(f"Error while updating laundry order: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def delete_laundry_order(order_id):
    """Deletes a laundry order called by orderID."""
    conn = create_connection()
    if not conn:
        return
    cursor = conn.cursor()
    try:
        o_id = order_id.strip().upper()
        if not record_exists(cursor, "laundryOrder", "orderID", o_id):
            print(f"Error: Order ID '{o_id}' does not exist.")
            return

        cursor.execute("DELETE FROM laundryOrder WHERE orderID = %s;", (o_id,))
        conn.commit()
        print(f"Successfully deleted order '{o_id}'.")
    except Error as e:
        print(f"Error while deleting laundry order: {e}")
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


# =====================================================================
# INTERACTIVE CLI MENU
# =====================================================================

BRANCH_HEADERS = ["Code", "Name", "Phone", "Email", "Street", "City", "Status"]

EMPLOYEE_HEADERS = [
    "ID", "Branch", "First Name", "Last Name", "Role", "Year Hired",
    "Street", "City", "Phone", "Email", "Status"
]

CUSTOMER_HEADERS = [
    "ID", "First Name", "Last Name", "Street", "City",
    "Phone", "Email", "Date Joined", "Status", "Branch"
]

ORDER_HEADERS = [
    "Order ID", "Customer ID", "Branch Code", "Service Type",
    "Weight (kg)", "Order Date", "Total (PHP)", "Status"
]

BRANCH_REVENUE_REPORT_HEADERS = [
    "Branch Code",
    "Branch Name",
    "City",
    "Wash Orders",
    "Dry Orders",
    "Wash & Dry Orders",
    "Total Orders",
    "Total Weight (kg)",
    "Total Revenue (PHP)",
]

CUSTOMER_ENGAGEMENT_REPORT_HEADERS = [
    "Branch Code",
    "Branch Name",
    "City",
    "New Customers",
]

def get_branch_revenue_report(year, month):
    conn = create_connection()
    if not conn:
        print("Error: Could not connect to database.")
        return None
    cursor = conn.cursor()
    try:
        query = """
            SELECT
                b.branchCode,
                b.branchName,
                b.city,
                COALESCE(SUM(CASE WHEN o.serviceType = 'wash' THEN 1 ELSE 0 END), 0) AS wash_orders,
                COALESCE(SUM(CASE WHEN o.serviceType = 'dry' THEN 1 ELSE 0 END), 0) AS dry_orders,
                COALESCE(SUM(CASE WHEN o.serviceType = 'wash & dry' THEN 1 ELSE 0 END), 0) AS wash_dry_orders,
                COUNT(o.orderID) AS total_orders,
                COALESCE(ROUND(SUM(o.weightInKg), 2), 0.00) AS total_weight,
                COALESCE(ROUND(SUM(o.totalAmount), 2), 0.00) AS total_revenue
            FROM branch b
            INNER JOIN laundryOrder o
                ON b.branchCode = o.branchCode
            WHERE YEAR(o.orderDate) = %s
              AND MONTH(o.orderDate) = %s
            GROUP BY b.branchCode, b.branchName, b.city
            ORDER BY b.branchCode;
        """
        cursor.execute(query, (int(year), int(month)))
        return cursor.fetchall()
    except Error as e:
        print(f"Error generating branch revenue report: {e}")
        return None
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def get_customer_engagement_report(year, month):
    conn = create_connection()
    if not conn:
        print("Error: Could not connect to database.")
        return None
    cursor = conn.cursor()
    try:
        query = """
            SELECT
                b.branchCode,
                b.branchName,
                b.city,
                COUNT(c.customerID) AS new_customers
            FROM branch b
            INNER JOIN customer c
                ON b.branchCode = c.registeredAtBranch
            WHERE YEAR(c.dateJoined) = %s
              AND MONTH(c.dateJoined) = %s
            GROUP BY b.branchCode, b.branchName, b.city
            ORDER BY b.branchCode;
        """
        cursor.execute(query, (int(year), int(month)))
        return cursor.fetchall()
    except Error as e:
        print(f"Error generating customer engagement report: {e}")
        return None
    finally:
        cursor.close()
        if conn.is_connected():
            conn.close()


def run_cli():
    while True:
        try:
            print("\n=== LAUNDROMAT DATABASE SYSTEM ===")
            print("1. Branch Management (Admin)")
            print("2. Employee Management (Admin)")
            print("3. Customer Management (Employee)")
            print("4. Laundry Orders Management (Employee)")
            print("0. Exit")
            print("Type '/cancel' if you wish to withdraw from a function.")
            choice = ask("Select an option: ")

            if choice == "1":
                print("\n[Branch] 1) Add  2) View/Filter  3) Update  4) Delete")
                sub = ask("Action: ")

                if sub == "1":
                    pk = ask("Admin Passkey: ")
                    if not verify_passkey(pk, ADMIN_PASSKEY, "administrator"):
                        continue
                    code = ask("Manual Branch Code (leave blank for auto): ", allow_blank = True, upper = True)
                    name = ask("Branch Name: ")
                    phone = prompt_valid_mobile("Mobile (11 digits): ")
                    email = prompt_valid_email("Email (@gmail.com, @yahoo.com, @outlook.com): ")
                    street = ask("Street: ")
                    city = ask("City: ")
                    add_branch(pk, name, phone, email, street, city, code)

                elif sub == "2":
                    pk = ask("Admin Passkey: ")
                    if not verify_passkey(pk, ADMIN_PASSKEY, "administrator"):
                        continue
                    mode = ask("Search by branchCode, 'ALL', or type 'CITY' to filter by city: ")
                    if mode.lower() == "city":
                        city_f = ask("Enter Philippine City (do not include the word 'City'): ")
                        view_branch_records(pk, city_filter = city_f)
                    else:
                        view_branch_records(pk, search_term = mode)

                elif sub == "3":
                    pk = ask("Admin Passkey: ")
                    if not verify_passkey(pk, ADMIN_PASSKEY, "administrator"):
                        continue
                    code = ask("Target Branch Code: ", upper = True)
                    row = fetch_record("branch", "branchCode", code)
                    if not row:
                        print(f"Error: Branch '{code}' was not found.")
                        continue

                    print_record_table(BRANCH_HEADERS, row, title = f"Current Branch [{code}]")
                    name = ask("New Name (blank to skip): ", allow_blank = True)
                    phone = prompt_valid_mobile("New Mobile (blank to skip): ", allow_blank = True)
                    email = prompt_valid_email("New Email (blank to skip): ", allow_blank = True)
                    street = ask("New Street (blank to skip): ", allow_blank = True)
                    city = ask("New City (blank to skip): ", allow_blank = True)
                    status = ask("New Status ('in operation' / 'permanently closed', blank to skip): ", allow_blank = True)
                    if status is not None:
                        status = status.lower()
                    update_branch(pk, code, name, phone, email, street, city, status)

                elif sub == "4":
                    pk = ask("Admin Passkey: ")
                    if not verify_passkey(pk, ADMIN_PASSKEY, "administrator"):
                        continue
                    code = ask("Target Branch Code to delete: ", upper = True)
                    row = fetch_record("branch", "branchCode", code)
                    if not row:
                        print(f"Error: Branch '{code}' was not found.")
                        continue

                    print_record_table(BRANCH_HEADERS, row, title = f"Branch to Delete [{code}]")
                    confirm = ask(f"Delete branch '{code}'? (y/n): ").lower()
                    if confirm == "y":
                        delete_branch(pk, code)
                    else:
                        print("Deletion cancelled.")

                else:
                    print("Invalid branch action.")

            elif choice == "2":
                print("\n[Employee] 1) Add  2) View/Filter  3) Update  4) Delete")
                sub = ask("Action: ")

                if sub == "1":
                    pk = ask("Admin Passkey: ")
                    if not verify_passkey(pk, ADMIN_PASSKEY, "administrator"):
                        continue
                    branch_c = ask("Working At Branch Code: ", upper = True)
                    role = ask("Role: ")
                    yr = ask("Year Hired (YYYY): ")
                    fn = ask("First Name: ")
                    ln = ask("Last Name: ")
                    street = ask("Street: ")
                    city = ask("City: ")
                    phone = prompt_valid_mobile("Mobile (11 digits): ")
                    email = prompt_valid_email("Email (@gmail.com, @yahoo.com, @outlook.com): ")
                    add_employee(pk, branch_c, role, yr, fn, ln, street, city, email, phone)

                elif sub == "2":
                    pk = ask("Admin Passkey: ")
                    if not verify_passkey(pk, ADMIN_PASSKEY, "administrator"):
                        continue
                    mode = ask("Search by employeeID, 'ALL', or type 'YEAR' to filter by yearHired: ")
                    if mode.lower() == "year":
                        yr_f = ask("Enter Year Hired: ")
                        view_employee_records(pk, year_hired_filter = yr_f)
                    else:
                        view_employee_records(pk, search_term = mode)

                elif sub == "3":
                    pk = ask("Admin Passkey: ")
                    if not verify_passkey(pk, ADMIN_PASSKEY, "administrator"):
                        continue
                    eid = ask("Target Employee ID: ", upper = True)
                    row = fetch_record("employee", "employeeID", eid)
                    if not row:
                        print(f"Error: Employee ID '{eid}' was not found.")
                        continue

                    print_record_table(EMPLOYEE_HEADERS, row, title = f"Current Employee [{eid}]")
                    st = ask("New Activity Status ('active'/'on leave'/'resigned', blank to skip): ", allow_blank = True)
                    if st is not None:
                        st = st.lower()
                    role = ask("New Role (blank to skip): ", allow_blank = True)
                    street = ask("New Street (blank to skip): ", allow_blank = True)
                    city = ask("New City (blank to skip): ", allow_blank = True)
                    email = prompt_valid_email("New Email (blank to skip): ", allow_blank = True)
                    phone = prompt_valid_mobile("New Mobile (blank to skip): ", allow_blank = True)
                    b_code = ask("New Working Branch Code (blank to skip): ", allow_blank = True, upper = True)
                    update_employee(pk, eid, st, role, street, city, email, phone, b_code)

                elif sub == "4":
                    pk = ask("Admin Passkey: ")
                    if not verify_passkey(pk, ADMIN_PASSKEY, "administrator"):
                        continue
                    eid = ask("Target Employee ID to delete: ", upper = True)
                    row = fetch_record("employee", "employeeID", eid)
                    if not row:
                        print(f"Error: Employee ID '{eid}' was not found.")
                        continue

                    print_record_table(EMPLOYEE_HEADERS, row, title = f"Employee to Delete [{eid}]")
                    confirm = ask(f"Delete employee '{eid}'? (y/n): ").lower()
                    if confirm == "y":
                        delete_employee(pk, eid)
                    else:
                        print("Deletion cancelled.")

                else:
                    print("Invalid employee action.")

            elif choice == "3":
                print("\n[Customer] 1) Add  2) View/Filter  3) Update  4) Delete")
                sub = ask("Action: ")

                if sub == "1":
                    pk = ask("Employee Passkey: ")
                    if not verify_passkey(pk, EMPLOYEE_PASSKEY, "employee"):
                        continue
                    b_code = ask("Registered At Branch Code: ", upper = True)
                    fn = ask("First Name: ")
                    ln = ask("Last Name: ")
                    street = ask("Street: ")
                    city = ask("City: ")
                    phone = prompt_valid_mobile("Mobile (11 digits): ")
                    email = prompt_valid_email("Email (@gmail.com, @yahoo.com, @outlook.com): ")
                    add_customer(pk, b_code, fn, ln, street, city, phone, email)

                elif sub == "2":
                    pk = ask("Employee Passkey: ")
                    if not verify_passkey(pk, EMPLOYEE_PASSKEY, "employee"):
                        continue
                    term = ask("Enter customerID, 'ALL', or 'expired': ")
                    view_customer_records(term)

                elif sub == "3":
                    pk = ask("Employee Passkey: ")
                    if not verify_passkey(pk, EMPLOYEE_PASSKEY, "employee"):
                        continue
                    cid = ask("Target Customer ID: ", upper = True)
                    row = fetch_record("customer", "customerID", cid)
                    if not row:
                        print(f"Error: Customer ID '{cid}' was not found.")
                        continue

                    print_record_table(CUSTOMER_HEADERS, row, title = f"Current Customer [{cid}]")
                    st = ask("New Membership Status ('active'/'expired', blank to skip): ", allow_blank = True)
                    if st is not None:
                        st = st.lower()
                    street = ask("New Street (blank to skip): ", allow_blank = True)
                    city = ask("New City (blank to skip): ", allow_blank = True)
                    email = prompt_valid_email("New Email (blank to skip): ", allow_blank = True)
                    phone = prompt_valid_mobile("New Mobile (blank to skip): ", allow_blank = True)
                    update_customer(cid, st, street, city, email, phone)

                elif sub == "4":
                    pk = ask("Employee Passkey: ")
                    if not verify_passkey(pk, EMPLOYEE_PASSKEY, "employee"):
                        continue
                    cid = ask("Target Customer ID to delete: ", upper = True)
                    row = fetch_record("customer", "customerID", cid)
                    if not row:
                        print(f"Error: Customer ID '{cid}' was not found.")
                        continue

                    print_record_table(CUSTOMER_HEADERS, row, title = f"Customer to Delete [{cid}]")
                    confirm = ask(f"Delete customer '{cid}'? (y/n): ").lower()
                    if confirm == "y":
                        delete_customer(cid)
                    else:
                        print("Deletion cancelled.")

                else:
                    print("Invalid customer action.")

            elif choice == "4":
                print("\n[Laundry Orders] 1) Add  2) View/Filter  3) Update  4) Delete")
                sub = ask("Action: ")

                if sub == "1":
                    pk = ask("Employee Passkey: ")
                    if not verify_passkey(pk, EMPLOYEE_PASSKEY, "employee"):
                        continue
                    b_code = ask("Branch Code: ", upper = True)
                    cid = ask("Customer ID: ", upper = True)
                    srv = ask("Service Type ('dry', 'wash', 'wash & dry'): ")
                    wt = ask("Weight in KG: ")
                    add_laundry_order(pk, b_code, cid, srv, wt)

                elif sub == "2":
                    pk = ask("Employee Passkey: ")
                    if not verify_passkey(pk, EMPLOYEE_PASSKEY, "employee"):
                        continue
                    mode = ask("Search by orderID, 'ALL', or type 'SERVICE' to filter by serviceType: ")
                    if mode.lower() == "service":
                        srv_f = ask("Enter Service Type ('dry', 'wash', 'wash & dry'): ")
                        view_laundry_orders(service_type_filter = srv_f)
                    else:
                        view_laundry_orders(search_term = mode)

                elif sub == "3":
                    pk = ask("Employee Passkey: ")
                    if not verify_passkey(pk, EMPLOYEE_PASSKEY, "employee"):
                        continue
                    oid = ask("Target Order ID: ", upper = True)
                    row = fetch_record("laundryOrder", "orderID", oid)
                    if not row:
                        print(f"Error: Order ID '{oid}' was not found.")
                        continue

                    print_record_table(ORDER_HEADERS, row, title = f"Current Order [{oid}]")
                    st = ask("New Order Status ('processing' / 'done'): ").lower()
                    update_laundry_order(oid, st)

                elif sub == "4":
                    pk = ask("Employee Passkey: ")
                    if not verify_passkey(pk, EMPLOYEE_PASSKEY, "employee"):
                        continue
                    oid = ask("Target Order ID to delete: ", upper = True)
                    row = fetch_record("laundryOrder", "orderID", oid)
                    if not row:
                        print(f"Error: Order ID '{oid}' was not found.")
                        continue

                    print_record_table(ORDER_HEADERS, row, title = f"Order to Delete [{oid}]")
                    confirm = ask(f"Delete order '{oid}'? (y/n): ").lower()
                    if confirm == "y":
                        delete_laundry_order(oid)
                    else:
                        print("Deletion cancelled.")

                else:
                    print("Invalid order action.")

            elif choice == "0":
                print("Exiting application.")
                break

            else:
                print("Invalid choice. Please try again.")

        except CancelAction:
            print("\nAction cancelled. Returning to main menu.")
            continue


if __name__ == "__main__":
    run_cli()