s = open("app.py", encoding="utf-8").read()
if 'id="trend-chart"' in s:
    raise SystemExit("graph already added")
marker = '<h3 style="margin-top:0">Latest violations</h3>'
idx = s.index(marker)
panel_start = s.rfind('<div class="panel">', 0, idx)
NEW = r'''<div class="panel" id="trend-chart">
  <h3 style="margin-top:0">Daily trend (graph)</h3>
  {% set n = daily|length %}
  {% set mx = max_daily if max_daily else 1 %}
  {% if n %}
  <style>.pt { transition: r .12s; cursor: pointer; } .pt:hover { r: 8; }</style>
  {% set pts = namespace(line='') %}
  {% for day, c in daily %}
    {% set x = 50 + (loop.index0 * 480 / (n - 1) if n > 1 else 240) %}
    {% set y = 180 - (c / mx * 150) %}
    {% set pts.line = pts.line ~ x ~ ',' ~ y ~ ' ' %}
  {% endfor %}
  {% set xlast = 530 if n > 1 else 240 %}
  {% set xfirst = 50 if n > 1 else 240 %}
  <svg viewBox="0 0 580 230" style="width:100%; max-width:680px;">
    <line x1="50" y1="180" x2="540" y2="180" stroke="#bbb"/>
    <line x1="50" y1="105" x2="540" y2="105" stroke="#eee"/>
    <line x1="50" y1="30" x2="540" y2="30" stroke="#eee"/>
    <line x1="50" y1="30" x2="50" y2="180" stroke="#bbb"/>
    <text x="42" y="184" font-size="11" fill="#777" text-anchor="end">0</text>
    <text x="42" y="109" font-size="11" fill="#777" text-anchor="end">{{ (mx / 2)|round(1) }}</text>
    <text x="42" y="34" font-size="11" fill="#777" text-anchor="end">{{ mx }}</text>
    {% if n > 1 %}
    <polygon points="{{ xfirst }},180 {{ pts.line }}{{ xlast }},180" fill="rgba(47,158,107,0.13)"/>
    <polyline points="{{ pts.line }}" fill="none" stroke="#2f9e6b" stroke-width="3" stroke-linejoin="round"/>
    {% endif %}
    {% for day, c in daily %}
      {% set x = 50 + (loop.index0 * 480 / (n - 1) if n > 1 else 240) %}
      {% set y = 180 - (c / mx * 150) %}
      <circle class="pt" cx="{{ x }}" cy="{{ y }}" r="5" fill="#2f9e6b" stroke="#fff" stroke-width="2"><title>{{ day }}: {{ c }} violations</title></circle>
      <text x="{{ x }}" y="{{ y - 11 }}" font-size="12" font-weight="bold" fill="#222" text-anchor="middle">{{ c }}</text>
      <text x="{{ x }}" y="200" font-size="11" fill="#555" text-anchor="middle">{{ (day|string)[5:] }}</text>
    {% endfor %}
    <text x="290" y="222" font-size="11" fill="#999" text-anchor="middle">date (month-day)</text>
  </svg>
  {% else %}<p>No data yet.</p>{% endif %}
</div>

'''
s = s[:panel_start] + NEW + s[panel_start:]
open("app.py", "w", encoding="utf-8").write(s)
print("graph added")
