from datetime import datetime, timedelta
import db

DUE_DAYS = 14


def record_violation(track_id, vtype, plate=None, ocr_conf=None,
                     frame_path=None, crop_path=None,
                     speed=None, limit=None, location="Camera 1", fine=None):
    """Insert a violation row. If `fine` = (tier, amount, over_kmh) is given, also insert a fine row.
    Returns the new violation id."""
    now = datetime.now()
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO violations (track_id, violation_type, speed_kmh, speed_limit, plate_number, "
        "ocr_confidence, frame_path, plate_crop_path, detected_at, location) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (track_id, vtype, speed, limit, plate, ocr_conf, frame_path, crop_path, now, location),
    )
    vid = cur.lastrowid
    if fine:
        tier, amount, over = fine
        cur.execute(
            "INSERT INTO fines (violation_id, plate_number, amount, issued_at, due_date) "
            "VALUES (%s,%s,%s,%s,%s)",
            (vid, plate, amount, now, (now + timedelta(days=DUE_DAYS)).date()),
        )
    conn.commit()
    cur.close()
    conn.close()
    return vid
