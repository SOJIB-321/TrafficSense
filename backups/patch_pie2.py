s = open("app.py", encoding="utf-8").read()
start = s.index('<h3 style="margin-top:0">Violations per day (last 7 days with data)</h3>')
endmark = '{% else %}<p>No data yet.</p>{% endif %}'
end = s.index(endmark, start) + len(endmark)
NEW = r'''<h3 style="margin-top:0">Violations per day (last 7 days with data)</h3>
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
  {% else %}<p>No data yet.</p>{% endif %}'''
s = s[:start] + NEW + s[end:]
open("app.py", "w", encoding="utf-8").write(s)
print("interactive pie patched")
