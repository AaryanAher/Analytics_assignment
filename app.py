import os
import sys
import subprocess

if __name__ == "__main__":
    script = os.path.join(os.path.dirname(__file__), "streamlit_app.py")
    cmd = [sys.executable, "-m", "streamlit", "run", script]
    subprocess.call(cmd)
