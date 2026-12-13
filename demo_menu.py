import os
import subprocess
import sys

# (title, script, what it shows, needs MySQL?)
MENU = [
    ("Vehicle detection",        "detection.py",         "Detects and counts cars, motorcycles, buses, trucks", False),
    ("Vehicle tracking",         "tracking.py",          "Tracks each vehicle and counts it at the yellow line", False),
    ("Density and traffic",      "density_congestion.py","Detection now, density, LOW/HIGH traffic, vehicles passed", False),
    ("Speed estimation",         "speed_estimation.py",  "Live speed of every vehicle inside the orange zone", False),
    ("Wrong-way detection",      "wrongway_realtime.py", "Flags vehicles moving against their lane in red", False),
    ("Number plate detection",   "plate_detection.py",   "PLATE / NO PLATE boxes on each vehicle", False),
    ("Number plate reading",     "plate_ocr.py",         "Reads plate text and saves evidence photos", False),
    ("Helmet detection",         "helmet_detection.py",  "Riders with helmet in green; violations saved", True),
    ("Speed enforcement + fines","speed_enforcement.py", "Evidence photo, plate and fine saved to the database", True),
    ("Web dashboard",            "app.py",               "Open http://127.0.0.1:5000 (admin / officer login). Ctrl+C to stop", True),
]


def show_menu():
    print()
    print("=" * 66)
    print("  TrafficSense - AI Traffic Monitoring Demo")
    print("=" * 66)
    for i, (title, script, desc, db) in enumerate(MENU, start=1):
        tag = "  [needs MySQL]" if db else ""
        print(f"  {i:>2}. {title}{tag}")
        print(f"      {desc}")
    print("   0. Quit")
    print("-" * 66)
    print("  In a video window, press q to stop it and return here.")


def run(index):
    title, script, desc, db = MENU[index]
    if not os.path.exists(script):
        print(f"\n{script} was not found in this folder.")
        return
    if db:
        print("\nThis feature needs MySQL running in the XAMPP Control Panel.")
    print(f"\nStarting: {title} ...")
    try:
        subprocess.run([sys.executable, script])
    except KeyboardInterrupt:
        print("\nStopped.")


while True:
    show_menu()
    choice = input("Choose a number: ").strip()
    if choice == "0":
        print("Goodbye.")
        break
    if choice.isdigit() and 1 <= int(choice) <= len(MENU):
        run(int(choice) - 1)
    else:
        print("Please type a number from the list.")
