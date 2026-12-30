import psutil
import os

def get_memory_info():
    """Returns RAM statistics in GB and percentage (backed by /proc/meminfo on Linux)."""
    mem = psutil.virtual_memory()
    gb = 1024 ** 3
    return {
        "total_gb": round(mem.total / gb, 2),
        "used_gb": round(mem.used / gb, 2),
        "available_gb": round(mem.available / gb, 2),
        "percent": mem.percent
    }

def get_proc_meminfo_raw():
    """Optional helper demonstrating direct /proc/meminfo parsing."""
    data = {}
    if os.path.exists("/proc/meminfo"):
        try:
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    parts = line.split(":")
                    if len(parts) == 2:
                        data[parts[0].strip()] = parts[1].strip()
        except Exception:
            pass
    return data
