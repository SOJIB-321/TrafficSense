import sys
from werkzeug.security import generate_password_hash
import db

if len(sys.argv) != 4:
    raise SystemExit("Usage: python create_user.py USERNAME PASSWORD ROLE   (ROLE: admin or officer)")

username, password, role = sys.argv[1], sys.argv[2], sys.argv[3]
conn = db.get_connection()
cur = conn.cursor()
cur.execute("SELECT id FROM users WHERE username=%s", (username,))
if cur.fetchone():
    raise SystemExit(f"User '{username}' already exists.")
cur.execute(
    "INSERT INTO users (username, password_hash, role, created_at) VALUES (%s,%s,%s,NOW())",
    (username, generate_password_hash(password, method="pbkdf2:sha256"), role))
conn.commit()
print(f"Created user '{username}' with role '{role}'.")
