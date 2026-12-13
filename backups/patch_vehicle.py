s = open("app.py", encoding="utf-8").read()
if "r.vehicle_type" in s:
    raise SystemExit("already added")
s = s.replace('"v.frame_path, v.plate_crop_path, v.detected_at, f.amount, f.status "',
              '"v.vehicle_type, v.frame_path, v.plate_crop_path, v.detected_at, f.amount, f.status "', 1)
s = s.replace('<th>Type</th><th>Speed / Limit</th>', '<th>Type</th><th>Vehicle</th><th>Speed / Limit</th>', 1)
old = '<td><span class="tag {{ r.violation_type }}">{{ r.violation_type }}</span></td>'
s = s.replace(old, old + '\n      <td>{{ r.vehicle_type or "-" }}</td>', 1)
s = s.replace('<tr><td colspan="8">Nothing here yet.', '<tr><td colspan="9">Nothing here yet.', 1)
open("app.py", "w", encoding="utf-8").write(s)
print("Vehicle column added")
