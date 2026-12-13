s = open("app.py", encoding="utf-8").read()
if "stack_types" in s:
    raise SystemExit("stacked chart already added")

# 1. default values so the page never breaks
s = s.replace("daily=[], max_daily=0,", "daily=[], max_daily=0, stack=[], stack_types=[], stack_max=0,", 1)

# 2. new query (counts per day per type)
anchor = 'ctx["max_daily"] = max([c for _, c in ctx["daily"]], default=0)'
a = s.index(anchor) + len(anchor)
PYBLOCK = r'''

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
        ctx["stack_max"] = max([row[2] for row in ctx["stack"]], default=0)'''
s = s[:a] + PYBLOCK + s[a:]

# 3. remove the line graph panel if present
t0 = s.find('<div class="panel" id="trend-chart">')
if t0 != -1:
    t1 = s.index('<div class="panel">', t0 + 10)
    s = s[:t0] + s[t1:]

# 4. stacked chart panel, placed beside the pie panel
STACKED = r'''<div class="panel" style="flex:1 1 460px;">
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
</div>'''

h3 = s.index("Violations per day (last 7 days with data)</h3>")
p0 = s.rfind('<div class="panel">', 0, h3)
m = s.index("{% else %}<p>No data yet.</p>{% endif %}", h3)
p1 = s.index("</div>", m) + len("</div>")
pie = s[p0 + len('<div class="panel">'):p1]
s = (s[:p0]
     + '<div style="display:flex; gap:16px; flex-wrap:wrap; align-items:stretch;">\n'
     + '<div class="panel" style="flex:1 1 340px;">' + pie + '\n'
     + STACKED + '\n</div>'
     + s[p1:])
open("app.py", "w", encoding="utf-8").write(s)
print("stacked chart added beside the pie chart")
