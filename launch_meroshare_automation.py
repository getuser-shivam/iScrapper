import subprocess
import sys

def launch_meroshare_automation():
    try:
        # Start the MeroShare Automation application in a new process
        subprocess.Popen([sys.executable, "meroshare_automation_app/meroshare_helper.py"])
    except Exception as e:
        print(f"Error launching MeroShare Automation: {e}")

if __name__ == "__main__":
    launch_meroshare_automation()
