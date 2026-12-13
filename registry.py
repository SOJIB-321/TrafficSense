import csv
import sys
from db import get_connection

# Synthetic demo data only. Names, addresses and plates are fake.
SEED = [
    ("DEMO1234", "Rahim Uddin (demo)", "House 12, Road 3, Dhanmondi, Dhaka (fake)", "Car"),
    ("DEMO5678", "Karim Hossain (demo)", "Flat 4B, Mirpur 10, Dhaka (fake)", "Motorcycle"),
    ("DEMO9012", "Nasrin Akter (demo)", "Road 7, Uttara, Dhaka (fake)", "Car"),
]


def normalize(text):
    return "".join(ch for ch in text.upper() if ch.isalnum())


def add_plate(plate, owner, address="", vehicle_type="Car"):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO vehicle_registry (plate_number, owner_name, address, vehicle_type) "
        "VALUES (%s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE owner_name=VALUES(owner_name), "
        "address=VALUES(address), vehicle_type=VALUES(vehicle_type)",
        (normalize(plate), owner, address, vehicle_type),
    )
    conn.commit()
    cur.close()
    conn.close()


def all_records():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT plate_number, owner_name, address, vehicle_type FROM vehicle_registry")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def lookup(plate):
    """Exact match first, then a match that is 1 character off (OCR slips)."""
    p = normalize(plate)
    records = all_records()
    for r in records:
        if r[0] == p:
            return r, "exact match"
    for r in records:
        if len(r[0]) == len(p) and sum(a != b for a, b in zip(r[0], p)) <= 1:
            return r, "close match (1 character different)"
    return None, "not found"


def show(plate):
    rec, how = lookup(plate)
    if rec:
        print(f"{plate}  ->  {rec[1]} | {rec[2]} | {rec[3]}   [{how}, registry plate {rec[0]}]")
    else:
        print(f"{plate}  ->  not in registry")


def match_csv(path="plates_log.csv"):
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            show(row["plate_text"])


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        raise SystemExit("Usage: python registry.py seed | list | lookup PLATE | "
                         "add PLATE OWNER [ADDRESS] [TYPE] | match")
    cmd = args[0]
    if cmd == "seed":
        for rec in SEED:
            add_plate(*rec)
        print(f"Seeded {len(SEED)} demo records.")
    elif cmd == "list":
        for r in all_records():
            print(r)
    elif cmd == "lookup" and len(args) >= 2:
        show(args[1])
    elif cmd == "add" and len(args) >= 3:
        add_plate(*args[1:5])
        print("Added/updated:", normalize(args[1]))
    elif cmd == "match":
        match_csv()
    else:
        raise SystemExit("Unknown command or missing arguments.")
