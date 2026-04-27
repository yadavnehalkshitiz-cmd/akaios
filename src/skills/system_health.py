"""
Aria Skill: System Health
Monitors CPU, RAM, and Disk usage.
"""
import psutil
import os

MANIFEST = {
    "name": "system_health",
    "description": "Check the current system resource usage (CPU, RAM, Disk).",
    "args": {
        "alert_threshold": "int — percentage at which to flag a warning (default: 85)"
    }
}

def run(args: dict, context=None) -> str:
    threshold = int(args.get("alert_threshold", 85))
    
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    # Get top process by CPU
    top_proc = None
    try:
        procs = sorted(psutil.process_iter(['name', 'cpu_percent']), key=lambda p: p.info['cpu_percent'], reverse=True)
        if procs:
            top_proc = procs[0].info
    except:
        pass

    status = "HEALTHY"
    if cpu > threshold or ram.percent > threshold:
        status = "WARNING: HIGH LOAD"
        
    report = [
        f"--- SYSTEM HEALTH: {status} ---",
        f"CPU Usage: {cpu}%",
        f"RAM Usage: {ram.percent}% ({ram.available // (1024*1024)}MB free / {ram.total // (1024*1024)}MB total)",
        f"Disk Usage: {disk.percent}%",
        f"Platform: {os.name.upper()} (Nodes: {os.cpu_count()} logical cores)"
    ]
    
    if top_proc:
        report.append(f"Top Process: {top_proc['name']} ({top_proc['cpu_percent']}%)")
        
    if ram.percent > threshold:
        report.append("\nTIP: Memory is tight. Try closing unused applications to improve neural performance.")
        
    return "\n".join(report)
