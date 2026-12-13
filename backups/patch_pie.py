s = open("app.py", encoding="utf-8").read()
start = s.index('<h3 style="margin-top:0">Violations per day (last 7 days with data)</h3>')
endmark = '{% else %}<p>No data yet.</p>{% endfor %}'
end = s.index(endmark, start) + len(endmark)
NEW = r'''<h3 style="margin-top:0">Violations per day (last 7 days with data)</h3>
  {% set colors = ['#2f9e6b','#2b7de9','#e8a33d','#d64545','#7b4fc2','#17a2b8','#8a8f98'] %}
  {% set tot = namespace(v=0) %}
  {% for day, c in daily %}{% set tot.v = tot.v + c %}{% endfor %}
  {% if tot.v %}
  {% set g = namespace(acc=0, css='') %}
  {% for day, c in daily %}
    {% set start = g.acc %}
    {% set g.acc = g.acc + (c / tot.v * 100) %}
    {% set g.css = g.css ~ colors[loop.index0 % 7] ~ ' ' ~ start ~ '% ' ~ g.acc ~ '%' ~ (',' if not loop.last else '') %}
  {% endfor %}
  <div style="display:flex; align-items:center; gap:28px; flex-wrap:wrap;">
    <div style="position:relative; width:180px; height:180px; border-radius:50%; background:conic-gradient({{ g.css }});">
      <div style="position:absolute; inset:38px; background:#fff; border-radius:50%; display:flex; flex-direction:column; align-items:center; justify-content:center; font-size:13px; color:#555;">
        <b style="font-size:22px; color:#222;">{{ tot.v }}</b>total
      </div>
    </div>
    <div>
      {% for day, c in daily %}
      <div style="display:flex; align-items:center; margin:5px 0; font-size:14px;">
        <span style="display:inline-block; width:14px; height:14px; border-radius:3px; margin-right:8px; background:{{ colors[loop.index0 % 7] }};"></span>
        <span style="width:100px;">{{ day }}</span>
        <b style="width:30px;">{{ c }}</b>
        <span style="color:#777;">{{ (c / tot.v * 100)|round(1) }}%</span>
      </div>
      {% endfor %}
    </div>
  </div>
  {% else %}<p>No data yet.</p>{% endif %}'''
s = s[:start] + NEW + s[end:]
open("app.py", "w", encoding="utf-8").write(s)
print("pie chart patched")
