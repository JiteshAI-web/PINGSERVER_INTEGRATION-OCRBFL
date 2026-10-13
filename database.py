# database.py
import os
import logging
import psycopg2
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables
load_dotenv()

# === Database Configuration ===
# Duplicate definitions removed – retained original init_dbg database: {e}")

DATABASE_CONFIG = {
    'host': os.getenv("DB_HOST", '192.168.1.199'),
    'database': os.getenv("DB_NAME", 'Bfl_ocr'),
    'user': os.getenv("DB_USER", 'bariflo'),
    'password': os.getenv("DB_PASSWORD", 'Bariflo@2401'),
}

def init_db():
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()

        # Table 1: extracted_receipts
        cur.execute('''
            CREATE TABLE IF NOT EXISTS extracted_receipts (
                id SERIAL PRIMARY KEY,
                user_id BIGINT,
                category VARCHAR(50),
                amount TEXT,
                datetime TEXT,
                transaction_id TEXT NULL,
                status VARCHAR(20) DEFAULT 'pending',
                person_name TEXT,
                upi_id TEXT NULL,
                receipt_image BYTEA NULL,
                assigned_to VARCHAR(50) NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')

        # Table 2: brochure
        cur.execute('''
            CREATE TABLE IF NOT EXISTS brochure (
                id SERIAL PRIMARY KEY,
                session_id UUID UNIQUE,
                slno TEXT,
                date TEXT,
                account_name TEXT,
                debit TEXT,
                credit TEXT,
                amount TEXT,
                time TEXT,
                reason TEXT,
                procured_from TEXT NULL,
                location TEXT NULL,
                additional_receipt BYTEA NULL,
                additional_receipt2 BYTEA NULL,
                upload_stamp BYTEA,
                receiver_signature TEXT,
                image BYTEA,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')

        # Table 3: users
        cur.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                email VARCHAR(100) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                esignature TEXT,
                signature_image BYTEA,
                status VARCHAR(10) DEFAULT 'pending',  -- New column for accept/reject status
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        
        # Table 4: admins - New table for admin users
        cur.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                id SERIAL PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                email VARCHAR(100) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                company_name VARCHAR(100),
                role VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        
        # Table 5: email - New table for email management
        cur.execute('''
            CREATE TABLE IF NOT EXISTS email (
                id SERIAL PRIMARY KEY,
                email_address VARCHAR(255) UNIQUE NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        
        # Table 6: tag_users - Tagged user list for Telegram OCR bot
        cur.execute('''
            CREATE TABLE IF NOT EXISTS tag_users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(100) NOT NULL,
                email VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        
        # Check if tag_users is empty, if so, pre-seed with existing members
        cur.execute("SELECT COUNT(*) FROM tag_users;")
        if cur.fetchone()[0] == 0:
            initial_tag_users = [
                ("Navalkishore Sharma", "res21.bariflo@outlook.com"),
                ("Sankar Patra", "lathe.bariflo@outlook.com"),
                ("Bhagabatiprasad Deo", "bhagabati.deo@bariflolabs.com"),
                ("Saurabha Panda", "saurabh@bariflolabs.com")
            ]
            for uname, uemail in initial_tag_users:
                cur.execute("INSERT INTO tag_users (username, email) VALUES (%s, %s);", (uname, uemail))
            logging.info("✅ Pre-seeded default tag_users in database")

        
        # Add forgot password OTP columns if they don't exist
        cur.execute("""
    SELECT column_name FROM information_schema.columns WHERE table_name='users' AND column_name='forgot_otp';
""")
        if not cur.fetchone():
            cur.execute('''
                ALTER TABLE users ADD COLUMN forgot_otp VARCHAR(6);
                ALTER TABLE users ADD COLUMN forgot_otp_expiry TIMESTAMP;
            ''')
            logging.info("✅ Added forgot_otp columns to users table")

        # Add forgot password OTP columns for admins if they don't exist
        cur.execute("""
            SELECT column_name FROM information_schema.columns WHERE table_name='admins' AND column_name='forgot_otp';
        """)
        if not cur.fetchone():
            cur.execute('''
                ALTER TABLE admins ADD COLUMN forgot_otp VARCHAR(6);
                ALTER TABLE admins ADD COLUMN forgot_otp_expiry TIMESTAMP;
            ''')
            logging.info("✅ Added forgot_otp columns to admins table")

        # Check and add status column if it doesn't exist
        cur.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='users' AND column_name='status';
        """)
        if not cur.fetchone():
            cur.execute('''
                ALTER TABLE users 
                ADD COLUMN status VARCHAR(10) DEFAULT 'pending';
            ''')
            logging.info("✅ Added status column to users table")

        # Check and add receipt_image column to extracted_receipts if it doesn't exist
        cur.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='extracted_receipts' AND column_name='receipt_image';
        """)
        if not cur.fetchone():
            cur.execute('''
                ALTER TABLE extracted_receipts 
                ADD COLUMN receipt_image BYTEA NULL;
            ''')
            logging.info("✅ Added receipt_image column to extracted_receipts table")

        # Check and add assigned_to column to extracted_receipts if it doesn't exist
        cur.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='extracted_receipts' AND column_name='assigned_to';
        """)
        if not cur.fetchone():
            cur.execute('''
                ALTER TABLE extracted_receipts 
                ADD COLUMN assigned_to VARCHAR(50) NULL;
            ''')
            logging.info("✅ Added assigned_to column to extracted_receipts table")

        # Check and add telegram_message_id and telegram_chat_id columns
        cur.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='extracted_receipts' AND column_name='telegram_message_id';
        """)
        if not cur.fetchone():
            cur.execute('''
                ALTER TABLE extracted_receipts 
                ADD COLUMN telegram_message_id VARCHAR(50) NULL,
                ADD COLUMN telegram_chat_id VARCHAR(50) NULL;
            ''')
            logging.info("✅ Added telegram tracking columns to extracted_receipts table")
            
        conn.commit()
        cur.close()
        conn.close()
        logging.info("✅ Database initialized successfully.")
    except Exception as e:
        logging.error(f"❌ Error initializing database: {e}")

def assign_receipt_to_user(transaction_id, name):
    """Assign a receipt to a specific user"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            UPDATE extracted_receipts
            SET assigned_to = %s
            WHERE transaction_id = %s;
        ''', (name, transaction_id))
        
        conn.commit()
        cur.close()
        conn.close()
        
        logging.info(f"✅ Receipt {transaction_id} assigned to {name}")
        return True
    except Exception as e:
        logging.error(f"❌ Failed to assign receipt to user: {e}")
        return False

def is_transaction_completed(transaction_id):
    """Check if a transaction has already been completed"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute("SELECT status FROM extracted_receipts WHERE transaction_id = %s AND status = 'completed' LIMIT 1", (transaction_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        return bool(row)
    except Exception as e:
        logging.error(f"❌ Error checking transaction status: {e}")
        return False

def add_signature_image_column():
    """Add signature_image column to users table if it doesn't exist"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        # Check if signature_image column exists
        cur.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='users' AND column_name='signature_image';
        """)
        
        if not cur.fetchone():
            cur.execute('''
                ALTER TABLE users 
                ADD COLUMN signature_image BYTEA;
            ''')
            logging.info("✅ Added signature_image column to users table")
            
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        logging.error(f"❌ Error adding signature_image column: {e}")

# Call this function after init_db to ensure column exists
add_signature_image_column()

def insert_extracted_receipt(user_id, category, fields, receipt_image=None, telegram_message_id=None, telegram_chat_id=None):
    """Insert extracted receipt data and return the record ID"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        # ✅ FIXED: Add RETURNING id to get the inserted record ID
        cur.execute('''
            INSERT INTO extracted_receipts (
                user_id, category, amount, datetime, transaction_id, person_name, upi_id, status, receipt_image, telegram_message_id, telegram_chat_id
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id;
        ''', (
            user_id,
            category,
            fields.get("Amount"),
            fields.get("Date & Time"),
            fields.get("Transaction ID"),
            fields.get("Person Name"),
            fields.get("UPI ID"),
            fields.get("status", "pending"),  # Default to 'pending'
            receipt_image,
            telegram_message_id,
            telegram_chat_id
        ))
        
        # ✅ FIXED: Get the returned record ID
        record_id = cur.fetchone()[0]
        
        conn.commit()
        cur.close()
        conn.close()
        
        logging.info(f"📝 Receipt inserted into database with ID: {record_id}")
        return record_id  # ✅ FIXED: Return the record ID
        
    except Exception as e:
        logging.error(f"❌ Failed to insert receipt: {e}")
        return None  # Return None if insertion fails

def insert_or_update_brochure(data):
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO brochure (
                session_id, slno, date, account_name, debit, credit,
                amount, time , reason, procured_from, location, receiver_signature
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ''', data)  # ✅ FIXED: Removed extra parentheses
         
        conn.commit()
        cur.close()
        conn.close()
        logging.info(f"✅ Brochure created ")
    except Exception as e:
        logging.error(f"❌ Failed to create brochure: {e}")

# ✅ NEW FUNCTION: Get specific receipt data by transaction_id
def get_receipt_by_transaction_id(transaction_id):
    """Get receipt data by transaction_id"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            SELECT id, transaction_id, amount, datetime, person_name, upi_id, status
            FROM extracted_receipts
            WHERE transaction_id = %s
            ORDER BY created_at DESC
            LIMIT 1;
        ''', (transaction_id,))
        
        row = cur.fetchone()
        cur.close()
        conn.close()
        
        if row:
            return {
                'id': row[0],
                'transaction_id': row[1],
                'amount': row[2],
                'datetime': row[3],
                'person_name': row[4],
                'upi_id': row[5],
                'status': row[6]
            }
        else:
            return None
            
    except Exception as e:
        logging.error(f"❌ Failed to get receipt by transaction_id {transaction_id}: {e}")
        return None

# User Management Functions
def register_user(username, email, password, esignature, signature_image=None, status="pending"):
    """
    Register a new user with optional signature image and status
    
    Args:
        username (str): Username
        email (str): Email address
        password (str): Hashed password
        esignature (str): Processed signature text (placeholder for drawn signatures)
        signature_image (bytes, optional): Actual signature image data
        status (str): User status ('pending', 'accepted', 'rejected')
    
    Returns:
        int: User ID if successful, None if failed
    """
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        # Insert user with signature image if provided
        if signature_image:
            cur.execute('''
                INSERT INTO users (username, email, password, esignature, signature_image, status)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id;
            ''', (username, email, password, esignature, signature_image, status))
        else:
            cur.execute('''
                INSERT INTO users (username, email, password, esignature, status)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id;
            ''', (username, email, password, esignature, status))
        
        user_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()
        
        logging.info(f"✅ User {username} ({email}) registered successfully with ID: {user_id} and status: {status}")
        return user_id
        
    except Exception as e:
        logging.error(f"❌ Failed to register user {username} ({email}): {e}")
        return None

def get_user_by_email(email):
    """Get user by email"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            SELECT id, username, email, password, esignature, signature_image, status
            FROM users
            WHERE email = %s;
        ''', (email,))
        
        row = cur.fetchone()
        cur.close()
        conn.close()
        
        if row:
            return {
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'password': row[3],
                'esignature': row[4],
                'signature_image': row[5],
                'status': row[6]
            }
        else:
            return None
            
    except Exception as e:
        logging.error(f"❌ Failed to get user by email {email}: {e}")
        return None

def get_user_by_username(username):
    """Get user by username"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            SELECT id, username, email, password, esignature, signature_image, status
            FROM users
            WHERE username = %s;
        ''', (username,))
        
        row = cur.fetchone()
        cur.close()
        conn.close()
        
        if row:
            return {
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'password': row[3],
                'esignature': row[4],
                'signature_image': row[5],
                'status': row[6]
            }
        else:
            return None
            
    except Exception as e:
        logging.error(f"❌ Failed to get user by username {username}: {e}")
        return None

def get_pending_users():
    """Get all users with pending status"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            SELECT id, username, email, esignature, created_at
            FROM users
            WHERE status = 'pending'
            ORDER BY created_at DESC;
        ''')
        
        rows = cur.fetchall()
        cur.close()
        conn.close()
        
        users = []
        for row in rows:
            users.append({
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'esignature': row[3],
                'created_at': row[4]
            })
            
        return users
        
    except Exception as e:
        logging.error(f"❌ Failed to get pending users: {e}")
        return []

def get_accepted_users():
    """Get all users with accepted status"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            SELECT id, username, email, esignature, created_at
            FROM users
            WHERE status = 'accepted'
            ORDER BY created_at DESC;
        ''')
        
        rows = cur.fetchall()
        cur.close()
        conn.close()
        
        users = []
        for row in rows:
            users.append({
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'esignature': row[3],
                'created_at': row[4]
            })
            
        return users
        
    except Exception as e:
        logging.error(f"❌ Failed to get accepted users: {e}")
        return []

def get_rejected_users():
    """Get all users with rejected status"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            SELECT id, username, email, esignature, created_at
            FROM users
            WHERE status = 'rejected'
            ORDER BY created_at DESC;
        ''')
        
        rows = cur.fetchall()
        cur.close()
        conn.close()
        
        users = []
        for row in rows:
            users.append({
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'esignature': row[3],
                'created_at': row[4]
            })
            
        return users
        
    except Exception as e:
        logging.error(f"❌ Failed to get rejected users: {e}")
        return []
def update_user_status(user_id, new_status):
    """Update a user's status in the users table."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            UPDATE users SET status = %s WHERE id = %s;
        ''', (new_status, user_id))
        conn.commit()
        cur.close()
        conn.close()
        logging.info(f"✅ Updated user ID {user_id} status to {new_status}")
        return True
    except Exception as e:
        logging.error(f"❌ Failed to update user {user_id} status: {e}")
        return False
def update_admin_password(email_address, new_hashed_password):
    """Update admin password for given email."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            UPDATE admins SET password = %s WHERE email = %s;
        ''', (new_hashed_password, email_address))
        conn.commit()
        cur.close()
        conn.close()
        logging.info(f"✅ Updated admin password for {email_address}")
        return True
    except Exception as e:
        logging.error(f"❌ Failed to update admin password for {email_address}: {e}")
        return False
        


def get_user_by_id(user_id):
    """Get user by ID"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            SELECT id, username, email, password, esignature, signature_image, status
            FROM users
            WHERE id = %s;
        ''', (user_id,))
        
        row = cur.fetchone()
        cur.close()
        conn.close()
        
        if row:
            return {
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'password': row[3],
                'esignature': row[4],
                'signature_image': row[5],
                'status': row[6]
            }
        else:
            return None
            
    except Exception as e:
        logging.error(f"❌ Failed to get user by ID {user_id}: {e}")
        return None

def register_admin(username, email, password, company_name, role):
    """Register a new admin user"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            INSERT INTO admins (username, email, password, company_name, role)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id;
        ''', (username, email, password, company_name, role))
        
        admin_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()
        
        logging.info(f"✅ Admin {username} registered successfully with ID: {admin_id}")
        return admin_id
        
    except Exception as e:
        logging.error(f"❌ Failed to register admin {username}: {e}")
        return None

def get_admin_by_email(email):
    """Get admin by email"""
    return get_admin_by_identifier(email)

def get_admin_by_identifier(identifier):
    """Get admin or authorized user by email or username"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        # 1. First check admins table
        cur.execute('''
            SELECT id, username, email, password, company_name, role
            FROM admins
            WHERE LOWER(email) = LOWER(%s) OR LOWER(username) = LOWER(%s);
        ''', (identifier, identifier))
        
        row = cur.fetchone()
        if row:
            cur.close()
            conn.close()
            return {
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'password': row[3],
                'company_name': row[4],
                'role': row[5],
                'source': 'admin'
            }
            
        # 2. If not found in admins, check users table (accepted users can log in as admin)
        cur.execute('''
            SELECT id, username, email, password, status
            FROM users
            WHERE (LOWER(email) = LOWER(%s) OR LOWER(username) = LOWER(%s))
              AND status = 'accepted';
        ''', (identifier, identifier))
        user_row = cur.fetchone()
        cur.close()
        conn.close()
        
        if user_row:
            return {
                'id': user_row[0],
                'username': user_row[1],
                'email': user_row[2],
                'password': user_row[3],
                'company_name': 'Bariflo Cybernetics',
                'role': 'Admin',
                'source': 'user'
            }
            
        return None
            
    except Exception as e:
        logging.error(f"❌ Failed to get admin by identifier {identifier}: {e}")
        return None

def add_email(email_address, description=""):
    """Add a new email to the email list"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            INSERT INTO email (email_address, description)
            VALUES (%s, %s)
            RETURNING id;
        ''', (email_address, description))
        
        email_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()
        
        logging.info(f"✅ Email {email_address} added successfully with ID: {email_id}")
        return email_id
        
    except Exception as e:
        logging.error(f"❌ Failed to add email {email_address}: {e}")
        return None

def get_all_emails():
    """Get all emails from the email list"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            SELECT id, email_address, description, created_at, updated_at
            FROM email
            ORDER BY created_at DESC;
        ''')
        
        rows = cur.fetchall()
        cur.close()
        conn.close()
        
        emails = []
        for row in rows:
            emails.append({
                'id': row[0],
                'email_address': row[1],
                'description': row[2],
                'created_at': row[3],
                'updated_at': row[4]
            })
            
        return emails
        
    except Exception as e:
        logging.error(f"❌ Failed to get emails: {e}")
        return []

def update_email(email_id, email_address, description=""):
    """Update an existing email in the email list"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            UPDATE email
            SET email_address = %s, description = %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s;
        ''', (email_address, description, email_id))
        
        conn.commit()
        cur.close()
        conn.close()
        
        logging.info(f"✅ Email ID {email_id} updated successfully")
        return True
        
    except Exception as e:
        logging.error(f"❌ Failed to update email ID {email_id}: {e}")
        return False

def delete_email(email_id):
    """Delete an email from the email list AND remove the matching user from users table."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        # First, get the email_address for this ID so we can cascade-delete related records
        cur.execute('SELECT email_address FROM email WHERE id = %s;', (email_id,))
        row = cur.fetchone()
        email_address = row[0] if row else None
        
        if email_address:
            # Delete matching user(s) from users table by email
            cur.execute('DELETE FROM users WHERE email = %s;', (email_address,))
            deleted_users = cur.rowcount
            if deleted_users > 0:
                logging.info(f"✅ Cascade-deleted {deleted_users} user(s) with email {email_address} from users table")
            # Delete matching tag_user(s) from tag_users table by email
            cur.execute('DELETE FROM tag_users WHERE email = %s;', (email_address,))
            deleted_tags = cur.rowcount
            if deleted_tags > 0:
                logging.info(f"✅ Cascade-deleted {deleted_tags} tag_user(s) with email {email_address} from tag_users table")
        
        # Now delete from email table
        cur.execute('DELETE FROM email WHERE id = %s;', (email_id,))
        
        conn.commit()
        cur.close()
        conn.close()
        
        logging.info(f"✅ Email ID {email_id} ({email_address}) deleted successfully")
        return True
        
    except Exception as e:
        logging.error(f"❌ Failed to delete email ID {email_id}: {e}")
        return False



# Admin OTP helper functions

def set_admin_forgot_otp(email_address, otp_code, expiry_minutes=5):
    """Store OTP and expiry for given admin email."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            UPDATE admins SET forgot_otp = %s, forgot_otp_expiry = CURRENT_TIMESTAMP + (%s * INTERVAL '1 minute')
            WHERE email = %s;
        ''', (otp_code, expiry_minutes, email_address))
        conn.commit()
        cur.close()
        conn.close()
        logging.info(f"✅ Set admin OTP for {email_address}")
        return True
    except Exception as e:
        logging.error(f"❌ Failed to set admin OTP for {email_address}: {e}")
        return False

def verify_admin_forgot_otp(email_address, otp_code):
    """Verify admin OTP is correct and not expired."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            SELECT forgot_otp, forgot_otp_expiry FROM admins WHERE email = %s;
        ''', (email_address,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        if not row:
            return False
        stored_otp, expiry = row
        logging.debug(f"Verifying OTP: received={otp_code}, stored={stored_otp}, expiry={expiry}")
        # Ensure stored OTP matches
        if stored_otp != otp_code:
            return False
        # Compare expiry using current time
        if not expiry or expiry < datetime.utcnow():
            return False
        return True
    except Exception as e:
        logging.error(f"❌ Failed to verify admin OTP for {email_address}: {e}")
        return False

def clear_admin_forgot_otp(email_address):
    """Clear admin OTP after use."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            UPDATE admins SET forgot_otp = NULL, forgot_otp_expiry = NULL WHERE email = %s;
        ''', (email_address,))
        conn.commit()
        cur.close()
        conn.close()
        logging.info(f"✅ Cleared admin OTP for {email_address}")
        return True
    except Exception as e:
        logging.error(f"❌ Failed to clear admin OTP for {email_address}: {e}")
        return False

def verify_forgot_otp(email_address, otp_code):
    """Verify OTP is correct and not expired."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            SELECT forgot_otp, forgot_otp_expiry FROM users WHERE email = %s;
        ''', (email_address,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        if not row:
            return False
        stored_otp, expiry = row
        if stored_otp != otp_code:
            return False
        if expiry < datetime.now():
            return False
        return True
    except Exception as e:
        logging.error(f"❌ Failed to verify OTP for {email_address}: {e}")
        return False

def clear_forgot_otp(email_address):
    """Clear OTP after use."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            UPDATE users SET forgot_otp = NULL, forgot_otp_expiry = NULL WHERE email = %s;
        ''', (email_address,))
        conn.commit()
        cur.close()
        conn.close()
        logging.info(f"✅ Cleared OTP for {email_address}")
        return True
    except Exception as e:
        logging.error(f"❌ Failed to clear OTP for {email_address}: {e}")
        return False

def email_exists_in_list(email_address):
    """Check if an email exists in the email list"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        
        cur.execute('''
            SELECT COUNT(*) FROM email
            WHERE email_address = %s;
        ''', (email_address,))
        
        count = cur.fetchone()[0]
        cur.close()
        conn.close()
        
        return count > 0
        
    except Exception as e:
        logging.error(f"❌ Failed to check email existence {email_address}: {e}")
        return False

# ==================== TAG USERS CRUD ====================

def get_all_tag_users():
    """Get all tag users ordered by id ASC"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('''
            SELECT id, username, email, created_at, updated_at
            FROM tag_users
            ORDER BY id ASC;
        ''')
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return [{
            'id': row[0],
            'username': row[1],
            'email': row[2],
            'created_at': row[3],
            'updated_at': row[4]
        } for row in rows]
    except Exception as e:
        logging.error(f"❌ Failed to get tag_users: {e}")
        return []

def get_tag_user_by_id(user_id):
    """Get a tag user by ID"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('SELECT id, username, email FROM tag_users WHERE id = %s;', (user_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row:
            return {'id': row[0], 'username': row[1], 'email': row[2]}
        return None
    except Exception as e:
        logging.error(f"❌ Failed to get tag user {user_id}: {e}")
        return None

def get_tag_user_by_name(username):
    """Get a tag user by username"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        # Normalize input username: remove spaces and lower case for matching stored sanitized usernames
        normalized_username = username.strip().replace(' ', '').lower()
        # Use REPLACE to ignore spaces in stored usernames and compare lowercased values
        cur.execute("SELECT id, username, email FROM tag_users WHERE REPLACE(LOWER(username), ' ', '') = %s LIMIT 1;", (normalized_username,))
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row:
            return {'id': row[0], 'username': row[1], 'email': row[2]}
        return None
    except Exception as e:
        logging.error(f"❌ Failed to get tag user by name {username}: {e}")
        return None

def add_tag_user(username, email):
    """Add a new tag user"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        sanitized_username = username.strip().replace(' ', '').lower()
        cur.execute('''
            INSERT INTO tag_users (username, email)
            VALUES (%s, %s)
            RETURNING id;
        ''', (sanitized_username, email.strip()))
        # Fetch the newly created ID before closing the cursor/connection
        new_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()
        return new_id
    except Exception as e:
        logging.error(f"❌ Failed to add tag user {username}: {e}")
        return None
def normalize_existing_tag_usernames():
    """Sanitize existing tag usernames by removing spaces and lowercasing them."""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        # Update usernames that contain spaces
        cur.execute("""
            UPDATE tag_users
            SET username = REPLACE(LOWER(username), ' ', '')
            WHERE username ~ ' '\n        """)
        conn.commit()
        cur.close()
        conn.close()
        logging.info("✅ Normalized existing tag usernames (removed spaces & lowercased).")
    except Exception as e:
        logging.error(f"❌ Failed to normalize tag usernames: {e}")

def init_tag_assignments_table():
    conn = psycopg2.connect(**DATABASE_CONFIG)
    cur = conn.cursor()
    # Drop existing table to ensure correct schema (if exists)
    cur.execute('DROP TABLE IF EXISTS tag_assignments')
    cur.execute('''
        CREATE TABLE tag_assignments (
            id SERIAL PRIMARY KEY,
            tag_user_id INTEGER REFERENCES tag_users(id) ON DELETE CASCADE,
            voucher_id TEXT,
            assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(tag_user_id, voucher_id)
        );
    ''')
    conn.commit()
    cur.close()
    conn.close()


# Call initialization at import time (after existing normalisation)
init_tag_assignments_table()

def is_task_already_assigned(tag_user_id, voucher_id) -> bool:
    conn = psycopg2.connect(**DATABASE_CONFIG)
    cur = conn.cursor()
    cur.execute('SELECT 1 FROM tag_assignments WHERE tag_user_id=%s AND voucher_id=%s', (tag_user_id, voucher_id))
    exists = cur.fetchone() is not None
    cur.close()
    conn.close()
    return exists

def record_tag_assignment(tag_user_id, voucher_id):
    conn = psycopg2.connect(**DATABASE_CONFIG)
    cur = conn.cursor()
    cur.execute('INSERT INTO tag_assignments (tag_user_id, voucher_id) VALUES (%s, %s) ON CONFLICT DO NOTHING', (tag_user_id, voucher_id))
    conn.commit()
    cur.close()
    conn.close()

def get_assigned_user(voucher_id):
    conn = psycopg2.connect(**DATABASE_CONFIG)
    cur = conn.cursor()
    cur.execute('SELECT tag_user_id FROM tag_assignments WHERE voucher_id=%s', (voucher_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if row:
        user_id = row[0]
        # fetch username from tag_users
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('SELECT username FROM tag_users WHERE id=%s', (user_id,))
        user_row = cur.fetchone()
        cur.close()
        conn.close()
        if user_row:
            return {'id': user_id, 'username': user_row[0]}
    return None

def update_tag_user(user_id, username, email):
    """Update an existing tag user"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        sanitized_username = username.strip().replace(' ', '').lower()
        cur.execute('''
            UPDATE tag_users
            SET username = %s, email = %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s;
        ''', (sanitized_username, email.strip(), user_id))
        conn.commit()
        cur.close()
        conn.close()
        logging.info(f"✅ Tag user ID {user_id} updated successfully")
        return True
    except Exception as e:
        logging.error(f"❌ Failed to update tag user {user_id}: {e}")
        return False

def delete_tag_user(user_id):
    """Delete a tag user"""
    try:
        conn = psycopg2.connect(**DATABASE_CONFIG)
        cur = conn.cursor()
        cur.execute('DELETE FROM tag_users WHERE id = %s;', (user_id,))
        conn.commit()
        cur.close()
        conn.close()
        logging.info(f"✅ Tag user ID {user_id} deleted successfully")
        return True
    except Exception as e:
        logging.error(f"❌ Failed to delete tag user {user_id}: {e}")
        return False

