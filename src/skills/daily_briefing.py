"""
Aria Skill: Daily Briefing
Generates a spoken morning digest — system status + time.
"""
import psutil
import os
from datetime import datetime

MANIFEST = {
    "name": "daily_briefing",
    "description": "Generate a full morning briefing including time, system health, and a motivational note.",
    "args": {}
}

def run(args: dict, context=None) -> str:
    now = datetime.now()
    hour = now.hour
    
    if hour < 12:
        greeting = "Good morning"
    elif hour < 17:
        greeting = "Good afternoon"
    else:
        greeting = "Good evening"
    
    time_str = now.strftime("%I:%M %p on %A, %B %d")
    
    # System stats
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    # Build briefing
    briefing = f"""{greeting}, Aman! It's {time_str}.

SYSTEM STATUS:
- CPU: {cpu:.1f}% load
- RAM: {ram.percent:.1f}% used ({ram.available // (1024**3):.1f} GB free)
- Disk: {disk.percent:.1f}% used ({disk.free // (1024**3):.1f} GB free)
- OS: {os.name.upper()}

Your AI companion Aria is fully operational and ready to help you conquer the day.
What would you like to start with?"""
    
    return briefing
