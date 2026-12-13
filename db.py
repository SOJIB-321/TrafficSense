import mysql.connector

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",       # XAMPP default
    "password": "",       # XAMPP default is empty
}
DB_NAME = "trafficsense"


def get_connection(database=True):
    cfg = dict(DB_CONFIG)
    if database:
        cfg["database"] = DB_NAME
    return mysql.connector.connect(**cfg)


def init_db(schema_path="schema.sql"):
    with open(schema_path, encoding="utf-8-sig") as f:
        statements = [s.strip() for s in f.read().split(";") if s.strip()]
    conn = get_connection(database=False)
    cur = conn.cursor()
    for s in statements:
        cur.execute(s)
    conn.commit()
    cur.close()
    conn.close()
    print(f"Database '{DB_NAME}' is ready ({len(statements)} statements run).")


if __name__ == "__main__":
    init_db()
