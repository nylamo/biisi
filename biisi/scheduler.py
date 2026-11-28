"""Tiny scheduler for the container: run `night` once a day at NIGHT_AT and `publish` every hour (publishes at PUBLISH_HOUR)."""
import os, subprocess, sys, time
from datetime import datetime
NIGHT_AT = os.environ.get("NIGHT_AT", "01:00")
last_night = last_pub = None
subprocess.run([sys.executable, "-m", "biisi", "publish"])
while True:
    now = datetime.now()
    if now.strftime("%H:%M") >= NIGHT_AT and last_night != now.date() and now.hour < 12:
        last_night = now.date()
        subprocess.run([sys.executable, "-m", "biisi", "night"])
    if last_pub != (now.date(), now.hour):
        last_pub = (now.date(), now.hour)
        subprocess.run([sys.executable, "-m", "biisi", "publish"])
    time.sleep(30)
