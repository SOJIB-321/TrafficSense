import csv
import io
import os
from functools import wraps
from flask import (Flask, render_template_string, send_from_directory, request,
                   redirect, url_for, session, Response)
from werkzeug.security import check_password_hash
import db

app = Flask(__name__)
app.secret_key = "change-this-secret-for-real-use"
EVIDENCE_DIR = "evidence"

LOGIN_PAGE = """
<!doctype html><html><head><meta charset="utf-8"><title>TrafficSense Login</title>
<style>
  body { font-family: Segoe UI, Arial, sans-serif; background: #12263f; display: flex;
         align-items: center; justify-content: center; height: 100vh; margin: 0; }
  form { background: #fff; padding: 28px 32px; border-radius: 10px; width: 300px; }
  h2 { margin: 0 0 16px; }
  input { width: 100%; padding: 9px; margin: 6px 0 12px; box-sizing: border-box; }
  button { width: 100%; padding: 10px; background: #2b7de9; color: #fff; border: 0; border-radius: 5px; font-size: 15px; }
  .err { color: #a12622; margin-bottom: 10px; font-size: 14px; }
</style></head><body>
<form method="post">
  <h2>TrafficSense</h2>
  {% if error %}<div class="err">{{ error }}</div>{% endif %}
  <label>Username</label><input name="username" autofocus>
  <label>Password</label><input name="password" type="password">
  <button type="submit">Log in</button>
</form></body></html>
"""

PAGE = """
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="15">
<title>TrafficSense Dashboard</title>
<style>
  body { font-family: Segoe UI, Arial, sans-serif; margin: 0; background: #f3f5f8; color: #1d2733; }
  header { background: #12263f; color: #fff; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; }
  header h1 { margin: 0; font-size: 22px; }
  header a { color: #fff; margin-left: 14px; font-size: 14px; }
  header small { opacity: .75; }
  main { padding: 20px 24px; }
  .cards { display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 20px; }
  .card { background: #fff; border-radius: 8px; padding: 16px 20px; min-width: 190px; box-shadow: 0 1px 3px rgba(0,0,0,.12); }
  .card .num { font-size: 30px; font-weight: 700; }
  .card .lbl { color: #667; font-size: 13px; }
  .panel { background: #fff; border-radius: 8px; padding: 16px 20px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,.12); }
  .bar-row { display: flex; align-items: center; margin: 6px 0; }
  .bar-name { width: 140px; font-size: 14px; }
  .bar { background: #2b7de9; height: 18px; border-radius: 3px; }
  .bar2 { background: #2f9e6b; height: 18px; border-radius: 3px; }
  .bar-val { margin-left: 8px; font-size: 14px; }
  table { border-collapse: collapse; width: 100%; font-size: 14px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid #e3e7ec; vertical-align: middle; }
  th { background: #f0f3f7; }
  img.thumb { height: 56px; border-radius: 4px; border: 1px solid #ccd; }
  .tag { padding: 2px 8px; border-radius: 10px; color: #fff; font-size: 12px; }
  .SPEED { background: #d9534f; } .HELMET { background: #f0ad4e; } .WRONGWAY { background: #6f42c1; }
  .err { background: #fdecea; color: #a12622; padding: 12px 16px; border-radius: 6px; margin-bottom: 16px; }
</style>
</head>
<body>
<header>
  <div><h1>TrafficSense - Violation Dashboard</h1><small>Auto-refreshes every 15 seconds</small></div>
  <div>
    <small>{{ user }} ({{ role }})</small>
    {% if role == "admin" %}<a href="/export.csv">Export CSV</a>{% endif %}
    <a href="/logout">Logout</a>
  </div>
</header>
<main>
{% if error %}<div class="err"><b>Database problem:</b> {{ error }}</div>{% endif %}

<div class="cards">
  <div class="card"><div class="num">{{ total }}</div><div class="lbl">Total violations</div></div>
  <div class="card"><div class="num">{{ fines_count }}</div><div class="lbl">Fines issued</div></div>
  <div class="card"><div class="num">{{ fines_total }}</div><div class="lbl">Total fines (BDT)</div></div>
</div>

<div class="panel">
  <h3 style="margin-top:0">Violations by type</h3>
  {% for name, c in by_type %}
    <div class="bar-row"><div class="bar-name">{{ name }}</div>
      <div class="bar" style="width: {{ (c / max_type * 300)|int if max_type else 0 }}px"></div>
      <div class="bar-val">{{ c }}</div></div>
  {% else %}<p>No violations recorded yet.</p>{% endfor %}
</div>

<div style="display:flex; gap:16px; flex-wrap:wrap; align-items:stretch;">
<div class="panel" style="flex:1 1 340px;">
  <h3 style="margin-top:0">Violations per day (last 7 days with data)</h3>
  {% set colors = ['#2f9e6b','#2b7de9','#e8a33d','#d64545','#7b4fc2','#17a2b8','#8a8f98'] %}
  {% set tot = namespace(v=0) %}
  {% for day, c in daily %}{% set tot.v = tot.v + c %}{% endfor %}
  {% if tot.v %}
  {% set CIRC = 439.82 %}
  {% set o = namespace(off=0) %}
  <div style="display:flex; align-items:center; gap:28px; flex-wrap:wrap;">
    <div style="position:relative; width:200px; height:200px;">
      <svg viewBox="0 0 200 200" width="200" height="200">
        <g transform="rotate(-90 100 100)">
          {% for day, c in daily %}
          {% set ln = c / tot.v * CIRC %}
          <circle class="pie-slice" data-i="{{ loop.index0 }}" data-day="{{ day }}" data-c="{{ c }}" data-pct="{{ (c / tot.v * 100)|round(1) }}" cx="100" cy="100" r="70" fill="none" stroke="{{ colors[loop.index0 % 7] }}" stroke-width="34" stroke-dasharray="{{ ln }} {{ CIRC - ln }}" stroke-dashoffset="{{ -o.off }}" style="cursor:pointer; transition:opacity .15s;"></circle>
          {% set o.off = o.off + ln %}
          {% endfor %}
        </g>
      </svg>
      <div style="position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; pointer-events:none; color:#555; font-size:12px; text-align:center; line-height:1.3;">
        <b id="pieNum" style="font-size:24px; color:#222;">{{ tot.v }}</b>
        <span id="pieLbl">total</span>
      </div>
    </div>
    <div>
      {% for day, c in daily %}
      <div class="pie-row" data-i="{{ loop.index0 }}" style="display:flex; align-items:center; margin:3px 0; padding:4px 8px; border-radius:6px; font-size:14px; color:#222; cursor:pointer;">
        <span style="display:inline-block; width:14px; height:14px; border-radius:3px; margin-right:8px; background:{{ colors[loop.index0 % 7] }};"></span>
        <span style="width:100px;">{{ day }}</span>
        <b style="width:30px;">{{ c }}</b>
        <span style="color:#777;">{{ (c / tot.v * 100)|round(1) }}%</span>
      </div>
      {% endfor %}
    </div>
  </div>
  <script>
  (function () {
    var slices = document.querySelectorAll('.pie-slice');
    var rows = document.querySelectorAll('.pie-row');
    var num = document.getElementById('pieNum');
    var lbl = document.getElementById('pieLbl');
    var total = num.textContent;
    var locked = -1;
    function show(i) {
      slices.forEach(function (s, k) {
        s.style.opacity = (i < 0 || k === i) ? 1 : 0.25;
        s.setAttribute('stroke-width', k === i ? 42 : 34);
      });
      rows.forEach(function (r, k) {
        r.style.background = (k === i) ? '#e8efff' : 'transparent';
        r.style.fontWeight = (k === i) ? '700' : '400';
      });
      if (i < 0) { num.textContent = total; lbl.textContent = 'total'; }
      else { num.textContent = slices[i].dataset.c; lbl.innerHTML = slices[i].dataset.day + '<br>' + slices[i].dataset.pct + '%'; }
    }
    function wire(list) {
      list.forEach(function (el, k) {
        el.addEventListener('mouseenter', function () { show(k); });
        el.addEventListener('mouseleave', function () { show(locked); });
        el.addEventListener('click', function () { locked = (locked === k) ? -1 : k; show(locked); });
      });
    }
    wire(slices);
    wire(rows);
  })();
  </script>
  {% else %}<p>No data yet.</p>{% endif %}
</div>
<div class="panel" style="flex:1 1 460px;">
  <h3 style="margin-top:0">Violations per day by type</h3>
  {% if stack %}
  {% set tcolors = {'SPEED':'#d9534f','HELMET':'#f0ad4e','WRONGWAY':'#7b4fc2'} %}
  {% set n = stack|length %}
  {% set mx = stack_max if stack_max else 1 %}
  {% set slot = 470 / n %}
  {% set bw = slot * 0.6 %}
  <style>.seg { transition: opacity .12s; cursor: pointer; } .seg:hover { opacity: .7; }</style>
  <svg viewBox="0 0 520 235" style="width:100%;">
    {% for t in stack_types %}
    <rect x="{{ 45 + loop.index0 * 105 }}" y="4" width="12" height="12" rx="2" fill="{{ tcolors.get(t, '#8a8f98') }}"/>
    <text x="{{ 62 + loop.index0 * 105 }}" y="14" font-size="12" fill="#333">{{ t|capitalize }}</text>
    {% endfor %}
    <line x1="40" y1="190" x2="515" y2="190" stroke="#bbb"/>
    <line x1="40" y1="110" x2="515" y2="110" stroke="#eee"/>
    <line x1="40" y1="30" x2="515" y2="30" stroke="#eee"/>
    <line x1="40" y1="30" x2="40" y2="190" stroke="#bbb"/>
    <text x="34" y="194" font-size="11" fill="#777" text-anchor="end">0</text>
    <text x="34" y="114" font-size="11" fill="#777" text-anchor="end">{{ (mx / 2)|round(1) }}</text>
    <text x="34" y="34" font-size="11" fill="#777" text-anchor="end">{{ mx }}</text>
    {% for day, counts, total in stack %}
      {% set x = 40 + loop.index0 * slot + (slot - bw) / 2 %}
      {% set cum = namespace(v=0) %}
      {% for t in stack_types %}
        {% set cnt = counts[loop.index0] %}
        {% if cnt %}
          <rect class="seg" x="{{ x }}" y="{{ 190 - (cum.v + cnt) / mx * 160 }}" width="{{ bw }}" height="{{ cnt / mx * 160 }}" fill="{{ tcolors.get(t, '#8a8f98') }}"><title>{{ day }} - {{ t }}: {{ cnt }}</title></rect>
          {% set cum.v = cum.v + cnt %}
        {% endif %}
      {% endfor %}
      <text x="{{ x + bw / 2 }}" y="{{ 190 - total / mx * 160 - 5 }}" font-size="12" font-weight="bold" fill="#222" text-anchor="middle">{{ total }}</text>
      <text x="{{ x + bw / 2 }}" y="206" font-size="11" fill="#555" text-anchor="middle">{{ (day|string)[5:] }}</text>
    {% endfor %}
    <text x="277" y="228" font-size="11" fill="#999" text-anchor="middle">date (month-day)</text>
  </svg>
  {% else %}<p>No data yet.</p>{% endif %}
</div>
</div>

<div class="panel">
  <h3 style="margin-top:0">Latest violations</h3>
  <table>
    <tr><th>ID</th><th>Time</th><th>Type</th><th>Vehicle</th><th>Speed / Limit</th><th>Plate</th><th>Fine</th><th>Evidence</th><th>Plate crop</th></tr>
    {% for r in rows %}
    <tr>
      <td>{{ r.id }}</td>
      <td>{{ r.detected_at }}</td>
      <td><span class="tag {{ r.violation_type }}">{{ r.violation_type }}</span></td>
      <td>{{ r.vehicle_type or "-" }}</td>
      <td>{% if r.speed_kmh %}{{ r.speed_kmh }} / {{ r.speed_limit }} km/h{% else %}-{% endif %}</td>
      <td>{{ r.plate_number or "not read" }}</td>
      <td>{% if r.amount %}{{ r.amount }} {{ r.status or "" }}{% else %}-{% endif %}</td>
      <td>{% if r.frame_file %}<a href="/evidence/{{ r.frame_file }}" target="_blank"><img class="thumb" src="/evidence/{{ r.frame_file }}"></a>{% endif %}</td>
      <td>{% if r.crop_file %}<a href="/evidence/{{ r.crop_file }}" target="_blank"><img class="thumb" src="/evidence/{{ r.crop_file }}"></a>{% endif %}</td>
    </tr>
    {% else %}<tr><td colspan="9">Nothing here yet. Run speed_enforcement.py to generate violations.</td></tr>{% endfor %}
  </table>
</div>

{% if role == "admin" %}
<div class="panel">
  <h3 style="margin-top:0">Recent activity (admin only)</h3>
  <table>
    <tr><th>Time</th><th>User</th><th>Action</th></tr>
    {% for a in activity %}<tr><td>{{ a.logged_at }}</td><td>{{ a.username or "?" }}</td><td>{{ a.action }}</td></tr>
    {% else %}<tr><td colspan="3">No activity yet.</td></tr>{% endfor %}
  </table>
</div>
{% endif %}
</main>
</body>
</html>
"""


def login_required(role=None):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if "user" not in session:
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                return "Forbidden: admin only", 403
            return fn(*a, **kw)
        return wrapper
    return deco


def log_action(user_id, action):
    try:
        conn = db.get_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO activity_logs (user_id, action, logged_at) VALUES (%s,%s,NOW())",
                    (user_id, action))
        conn.commit()
        cur.close()
        conn.close()
    except Exception:
        pass


def base(path):
    return os.path.basename(path.replace("\\", "/")) if path else None


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        u = request.form.get("username", "").strip()
        p = request.form.get("password", "")
        try:
            conn = db.get_connection()
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT id, username, password_hash, role FROM users WHERE username=%s", (u,))
            row = cur.fetchone()
            cur.close()
            conn.close()
            if row and check_password_hash(row["password_hash"], p):
                session["user"], session["uid"], session["role"] = row["username"], row["id"], row["role"]
                log_action(row["id"], "login")
                return redirect(url_for("index"))
            error = "Wrong username or password"
        except Exception as e:
            error = f"Database problem: {e}"
    return render_template_string(LOGIN_PAGE, error=error)


@app.route("/logout")
def logout():
    if "uid" in session:
        log_action(session["uid"], "logout")
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required()
def index():
    ctx = dict(error=None, total=0, fines_count=0, fines_total=0, by_type=[], max_type=0,
               daily=[], max_daily=0, stack=[], stack_types=[], stack_max=0, rows=[], activity=[],
               user=session["user"], role=session["role"])
    try:
        conn = db.get_connection()
        cur = conn.cursor(dictionary=True)

        cur.execute("SELECT COUNT(*) AS c FROM violations")
        ctx["total"] = cur.fetchone()["c"]

        cur.execute("SELECT violation_type, COUNT(*) AS c FROM violations GROUP BY violation_type")
        ctx["by_type"] = [(r["violation_type"], r["c"]) for r in cur.fetchall()]
        ctx["max_type"] = max([c for _, c in ctx["by_type"]], default=0)

        cur.execute("SELECT DATE(detected_at) AS d, COUNT(*) AS c FROM violations "
                    "GROUP BY DATE(detected_at) ORDER BY d DESC LIMIT 7")
        ctx["daily"] = [(str(r["d"]), r["c"]) for r in reversed(cur.fetchall())]
        ctx["max_daily"] = max([c for _, c in ctx["daily"]], default=0)

        cur.execute("SELECT DATE(detected_at) AS d, violation_type AS t, COUNT(*) AS c "
                    "FROM violations GROUP BY DATE(detected_at), violation_type")
        by_day = {}
        for r in cur.fetchall():
            by_day.setdefault(str(r["d"]), {})[r["t"] or "OTHER"] = r["c"]
        types = ["SPEED", "HELMET", "WRONGWAY"]
        for _m in by_day.values():
            for _t in _m:
                if _t not in types:
                    types.append(_t)
        ctx["stack_types"] = types
        ctx["stack"] = [(d, [by_day.get(d, {}).get(t, 0) for t in types], sum(by_day.get(d, {}).values()))
                        for d, _ in ctx["daily"]]
        ctx["stack_max"] = max([row[2] for row in ctx["stack"]], default=0)

        cur.execute("SELECT COUNT(*) AS c, COALESCE(SUM(amount), 0) AS s FROM fines")
        f = cur.fetchone()
        ctx["fines_count"], ctx["fines_total"] = f["c"], f["s"]

        cur.execute(
            "SELECT v.id, v.violation_type, v.speed_kmh, v.speed_limit, v.plate_number, "
            "v.vehicle_type, v.frame_path, v.plate_crop_path, v.detected_at, f.amount, f.status "
            "FROM violations v LEFT JOIN fines f ON f.violation_id = v.id "
            "ORDER BY v.id DESC LIMIT 50")
        rows = cur.fetchall()
        for r in rows:
            r["frame_file"] = base(r["frame_path"])
            r["crop_file"] = base(r["plate_crop_path"])
        ctx["rows"] = rows

        if session["role"] == "admin":
            cur.execute("SELECT a.logged_at, u.username, a.action FROM activity_logs a "
                        "LEFT JOIN users u ON u.id = a.user_id ORDER BY a.id DESC LIMIT 20")
            ctx["activity"] = cur.fetchall()
        cur.close()
        conn.close()
    except Exception as e:
        ctx["error"] = str(e)
    return render_template_string(PAGE, **ctx)


@app.route("/export.csv")
@login_required(role="admin")
def export_csv():
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT v.id, v.detected_at, v.violation_type, v.speed_kmh, v.speed_limit, v.plate_number, "
        "f.amount, f.status, f.due_date, v.frame_path "
        "FROM violations v LEFT JOIN fines f ON f.violation_id = v.id ORDER BY v.id")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "detected_at", "type", "speed_kmh", "speed_limit", "plate",
                "fine_amount", "fine_status", "due_date", "evidence"])
    w.writerows(rows)
    log_action(session["uid"], "export_csv")
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=violations.csv"})


@app.route("/evidence/<path:filename>")
@login_required()
def evidence(filename):
    return send_from_directory(EVIDENCE_DIR, filename)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
