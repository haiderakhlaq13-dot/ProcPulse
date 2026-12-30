import psutil
import platform
import os

def get_cpu_info():
    """Returns overall CPU usage, per-core usage, core counts, and basic system info."""
    return {
        "usage_percent": psutil.cpu_percent(interval=None),
        "per_core": psutil.cpu_percent(interval=None, percpu=True),
        "physical_cores": psutil.cpu_count(logical=False) or 0,
        "logical_cores": psutil.cpu_count(logical=True) or 0,
        "freq": psutil.cpu_freq().current if psutil.cpu_freq() else 0.0,
    }

def get_system_info():
    """Reads basic Linux system info and kernel version."""
    uptime = "N/A"
    if os.path.exists("/proc/uptime"):
        try:
            with open("/proc/uptime", "r") as f:
                uptime_seconds = float(f.readline().split()[0])
                hours = int(uptime_seconds // 3600)
                minutes = int((uptime_seconds % 3600) // 60)
                uptime = f"{hours}h {minutes}m"
        except Exception:
            pass

    return {
        "os": f"{platform.system()} {platform.release()}",
        "node": platform.node(),
        "uptime": uptime
    }
