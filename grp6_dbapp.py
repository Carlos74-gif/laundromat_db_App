import os
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
from datetime import date
import re

load_dotenv('password.env')

def create_connection():
    """Creates and returns a connection to the MySQL database."""
    try:
        connection = mysql.connector.connect(
            host='localhost',
            database='laundromat_db',
            user='root',
            password=os.getenv('LAUNDROMAT_DB_PASSWORD')
        )
        if connection.is_connected():
            return connection
    except Error as e:
        print(f"Error while connecting to MySQL: {e}")
        return None

def generate_customer_id(cursor):
    """Generates the next sequential ID in the format CS10000 to CS19999."""
    cursor.execute("SELECT customerID FROM customer ORDER BY customerID DESC LIMIT 1;")
    result = cursor.fetchone()
    
    if not result or not result[0]:
        return "CS10000"
    
    last_id = result[0]
    numeric_part = int(last_id[2:])
    next_numeric = numeric_part + 1
    
    return f"CS{next_numeric}"

def validate_email(email):
    """Validates that email ends with allowed domains from proposal."""
    allowed_domains = ("@gmail.com", "@yahoo.com", "@outlook.com")
    return email.lower().endswith(allowed_domains)

def validate_mobile(mobile):
    """Validates that mobile number is exactly 11 digits."""
    return mobile.isdigit() and len(mobile) == 11

def add_customer(first_name, last_name, middle_initial, street_address, city, branch_id, mobile_number, email):
    """Adds a new customer with validation rules matching the proposal."""
    if not validate_mobile(mobile_number):
        print("Error: Mobile number must be exactly 11 digits.")
        return
    
    if not validate_email(email):
        print("Error: Email must end with @gmail.com, @yahoo.com, or @outlook.com.")
        return

    connection = None
    cursor = None
    try:
        connection = create_connection()
        if connection:
            cursor = connection.cursor()
            
            # Verify branch exists first (good practice for foreign keys)
            cursor.execute("SELECT branchCode FROM branch WHERE branchCode = %s;", (branch_id,))
            if not cursor.fetchone():
                print(f"Error: Branch code '{branch_id}' does not exist.")
                return

            cust_id = generate_customer_id(cursor)
            current_date = date.today().strftime('%Y-%m-%d')
            status = 'active'
            
            query = """
                INSERT INTO customer (customerID, firstName, lastName, middleInitial, 
                                      custStreetAddress, custCity, registeredAtBranch, 
                                      custMobileNumber, custEmail, dateJoined, membershipStatus) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            values = (cust_id, first_name, last_name, middle_initial, 
                      street_address, city, branch_id, mobile_number, email, current_date, status)
            
            cursor.execute(query, values)
            connection.commit()
            print(f"Successfully registered customer {first_name} {last_name} with ID: {cust_id}!")

    except Error as e:
        print(f"Error while adding customer: {e}")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def view_customer_records(search_term="ALL"):
    """
    Handles viewing records based on proposal specs:
    - 'ALL' for entire table.
    - 'due' for filtered status.
    - Specific customerID with error message if not found.
    """
    connection = None
    cursor = None
    try:
        connection = create_connection()
        if connection:
            cursor = connection.cursor()
            search_clean = search_term.strip().lower()
            
            if search_clean == "all":
                cursor.execute("SELECT * FROM customer;")
                results = cursor.fetchall()
                print("\n--- All Customer Records ---")
                
            elif search_clean == "due":
                cursor.execute("SELECT * FROM customer WHERE LOWER(membershipStatus) = 'due';")
                results = cursor.fetchall()
                print("\n--- Customers with 'Due' Membership Status ---")
                
            else:
                query = "SELECT * FROM customer WHERE customerID = %s;"
                cursor.execute(query, (search_term.upper(),))
                results = cursor.fetchall()
                
                if not results:
                    print(f"Error: Customer ID '{search_term.upper()}' does not exist.")
                    return
                print(f"\n--- Record for Customer ID: {search_term.upper()} ---")
            
            if not results:
                print("No records found in the table.")
            else:
                for row in results:
                    print(f"ID: {row[0]} | Name: {row[1]} {row[3]}. {row[2]} | Address: {row[4]}, {row[5]} | Branch: {row[6]} | Phone: {row[7]} | Email: {row[8]} | Joined: {row[9]} | Status: {row[10]}")
            print("-" * 50)

    except Error as e:
        print(f"Error while fetching records: {e}")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def update_customer(customer_id, new_status=None, new_street=None, new_city=None, new_email=None, new_phone=None):
    """Updates existing customer records, returning an error message if the ID does not exist."""
    if new_phone and not validate_mobile(new_phone):
        print("Error: Updated mobile number must be exactly 11 digits.")
        return
    if new_email and not validate_email(new_email):
        print("Error: Updated email must end with @gmail.com, @yahoo.com, or @outlook.com.")
        return

    connection = None
    cursor = None
    try:
        connection = create_connection()
        if connection:
            cursor = connection.cursor()
            
            # Check if customer exists first
            cursor.execute("SELECT customerID FROM customer WHERE customerID = %s;", (customer_id.upper(),))
            if not cursor.fetchone():
                print(f"Error: Customer ID '{customer_id.upper()}' does not exist.")
                return

            updates = []
            values = []
            
            if new_status:
                updates.append("membershipStatus = %s")
                values.append(new_status)
            if new_street:
                updates.append("custStreetAddress = %s")
                values.append(new_street)
            if new_city:
                updates.append("custCity = %s")
                values.append(new_city)
            if new_email:
                updates.append("custEmail = %s")
                values.append(new_email)
            if new_phone:
                updates.append("custMobileNumber = %s")
                values.append(new_phone)
                
            if not updates:
                print("No updates provided.")
                return
                
            values.append(customer_id.upper())
            query = f"UPDATE customer SET {', '.join(updates)} WHERE customerID = %s;"
            
            cursor.execute(query, tuple(values))
            connection.commit()
            print(f"Successfully updated record for Customer ID: {customer_id.upper()}!")

    except Error as e:
        print(f"Error while updating customer: {e}")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def delete_customer(customer_id):
    """Removes a duplicate customer record, returning an error message if the ID does not exist."""
    connection = None
    cursor = None
    try:
        connection = create_connection()
        if connection:
            cursor = connection.cursor()
            
            # Check if customer exists first to return required error message
            cursor.execute("SELECT customerID FROM customer WHERE customerID = %s;", (customer_id.upper(),))
            if not cursor.fetchone():
                print(f"Error: Customer ID '{customer_id.upper()}' does not exist.")
                return

            query = "DELETE FROM customer WHERE customerID = %s;"
            cursor.execute(query, (customer_id.upper(),))
            connection.commit()
            
            print(f"Successfully removed customer duplicate ID: {customer_id.upper()}!")

    except Error as e:
        print(f"Error while deleting customer: {e}")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()