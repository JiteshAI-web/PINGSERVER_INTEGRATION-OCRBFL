import logging
from database import add_email, delete_email, get_all_emails, get_user_by_email, get_user_by_username, get_all_tag_users, add_tag_user, delete_tag_user, get_user_by_id

logging.basicConfig(level=logging.INFO)

def run_test():
    # Ensure clean state: add a test user and email
    test_email = "test.user@example.com"
    test_username = "Test User"
    # Add user directly
    # First, try to register a user (requires password etc.) for simplicity, insert directly
    import psycopg2, os
    conn = psycopg2.connect(**{k: os.getenv(v) for k, v in {
        "host": "DB_HOST",
        "port": "DB_PORT",
        "dbname": "DB_NAME",
        "user": "DB_USER",
        "password": "DB_PASSWORD"
    }.items() if os.getenv(v)})
    cur = conn.cursor()
    # Insert user (password placeholder)
    cur.execute("INSERT INTO users (username, email, password, esignature, status) VALUES (%s, %s, %s, %s, %s) RETURNING id;",
                (test_username, test_email, "hashed", "", "pending"))
    user_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    logging.info(f"Inserted test user id {user_id}")
    # Add to email list
    email_id = add_email(test_email, "test description")
    logging.info(f"Added email id {email_id}")
    # Verify user exists
    user = get_user_by_email(test_email)
    assert user is not None, "User should exist before delete"
    # Delete email
    result = delete_email(email_id)
    assert result, "delete_email should return True"
    # Verify user removed
    user_after = get_user_by_email(test_email)
    assert user_after is None, "User should be removed after email delete"
    logging.info("Cascade delete test passed.")

if __name__ == "__main__":
    run_test()
