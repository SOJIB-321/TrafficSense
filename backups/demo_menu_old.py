import subprocess
import sys

OPTIONS = {
    "1": ("Vehicle Detection", "detection.py"),
    "2": ("Vehicle Counting + Tracking", "tracking.py"),
    "3": ("Density + Congestion Detection", "density_congestion.py"),
    "4": ("Speed Estimation", "speed_estimation.py"),
}

def main():
    while True:
        print("\n=== TrafficSense Demo Menu ===")
        for key, (name, _) in OPTIONS.items():
            print(f"  {key}. {name}")
        print("  q. Quit")
        choice = input("Select a feature to run: ").strip().lower()

        if choice == "q":
            break
        elif choice in OPTIONS:
            name, script = OPTIONS[choice]
            print(f"\nRunning: {name}  (press 'q' in the video window to stop it)\n")
            subprocess.run([sys.executable, script])
        else:
            print("Invalid choice, try again.")

if __name__ == "__main__":
    main()
