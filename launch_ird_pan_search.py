import subprocess
import sys

def launch_ird_pan_search():
    try:
        # Start the IRD PAN Search application in a new process
        subprocess.Popen([sys.executable, "ird_pan_search_app/ird_pan_search_gui.py"])
    except Exception as e:
        print(f"Error launching IRD PAN Search: {e}")

if __name__ == "__main__":
    launch_ird_pan_search()

