import os
import signal
import psutil

def list_processes(search_query="", sort_by="cpu_percent", descending=True):
    """Lists running processes with optional search (name/PID) and sorting."""
    procs = []
    query = search_query.strip().lower()

    for p in psutil.process_iter(['pid', 'name', 'status', 'cpu_percent', 'memory_percent', 'nice']):
        try:
            info = p.info
            pid_str = str(info['pid'])
            name = info['name'] or ""

            if query and (query not in name.lower() and query not in pid_str):
                continue

            procs.append({
                "pid": info['pid'],
                "name": name,
                "status": info['status'],
                "cpu_percent": round(info['cpu_percent'] or 0.0, 1),
                "memory_percent": round(info['memory_percent'] or 0.0, 2),
                "nice": info['nice'] if info['nice'] is not None else 0
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    valid_keys = {"pid", "name", "cpu_percent", "memory_percent", "nice", "status"}
    key = sort_by if sort_by in valid_keys else "cpu_percent"
    procs.sort(key=lambda x: x[key], reverse=descending)
    return procs

def send_signal_to_process(pid, action):
    """Sends POSIX signals (terminate, kill, pause, resume) to a process."""
    try:
        pid = int(pid)
        if action == "terminate":
            os.kill(pid, signal.SIGTERM)
            return True, f"Sent SIGTERM to PID {pid}"
        elif action == "kill":
            os.kill(pid, signal.SIGKILL)
            return True, f"Sent SIGKILL to PID {pid}"
        elif action == "pause":
            os.kill(pid, signal.SIGSTOP)
            return True, f"Paused PID {pid} (SIGSTOP)"
        elif action == "resume":
            os.kill(pid, signal.SIGCONT)
            return True, f"Resumed PID {pid} (SIGCONT)"
        return False, "Unknown action"
    except PermissionError:
        return False, f"Permission denied for PID {pid}. Try running with sudo."
    except ProcessLookupError:
        return False, f"Process {pid} no longer exists."
    except Exception as e:
        return False, str(e)

def set_process_priority(pid, nice_value):
    """Adjusts Linux scheduling priority (nice value: -20 to 19)."""
    try:
        pid = int(pid)
        nice_value = int(nice_value)
        if nice_value < -20 or nice_value > 19:
            return False, "Nice value must be between -20 and 19."
        p = psutil.Process(pid)
        p.nice(nice_value)
        return True, f"Updated PID {pid} priority (nice) to {nice_value}"
    except psutil.AccessDenied:
        return False, f"Permission denied to change priority of PID {pid} (raising priority needs sudo)."
    except psutil.NoSuchProcess:
        return False, f"Process {pid} no longer exists."
    except Exception as e:
        return False, str(e)
