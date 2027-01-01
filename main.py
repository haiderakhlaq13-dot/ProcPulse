import os
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from collections import deque
from datetime import datetime

import psutil
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from cpu_monitor import get_cpu_info, get_system_info
from memory_monitor import get_memory_info
from process_manager import list_processes, send_signal_to_process, set_process_priority

def filter_processes(procs, query):
    """Keep only processes whose name or PID contains the search text."""
    query = query.strip().lower()
    if not query:
        return procs
    return [p for p in procs if query in p["name"].lower() or query in str(p["pid"])]


def count_states(procs):
    """Count processes per state group for the Process-State Visualiser."""
    counts = {"R": 0, "S": 0, "T": 0, "Z": 0}
    for p in procs:
        if p["status"] == "running":
            counts["R"] += 1
        elif p["status"] in ("sleeping", "idle", "disk-sleep"):
            counts["S"] += 1
        elif p["status"] in ("stopped", "tracing-stop"):
            counts["T"] += 1
        elif p["status"] == "zombie":
            counts["Z"] += 1
    return counts


def read_state(pid):
    """Ask the kernel (via psutil, /proc/<pid>/stat) for the current state."""
    try:
        return psutil.Process(pid).status()
    except psutil.NoSuchProcess:
        return "exited"
    except psutil.AccessDenied:
        return "unknown"


def blocked_reason(pid):
    """Return why a PID must not be signalled, or None if it is allowed."""
    if pid == os.getpid():
        return "This is ProcPulse itself. Pausing it would freeze the dashboard."
    if pid == 1:
        return "PID 1 is init/systemd, the parent of all processes."
    return None


class ProcPulseApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ProcPulse - Real-Time Linux System Monitor & Process-State Visualiser")
        self.root.geometry("1150x780")
        self.root.configure(bg="#1e1e2e")

        self.cpu_history = deque([0] * 30, maxlen=30)
        self.ram_history = deque([0] * 30, maxlen=30)
        self.sort_col = "cpu_percent"
        self.sort_desc = True

        self._setup_styles()
        self._build_ui()
        self.update_stats()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#2b2b3d", foreground="white",
                        fieldbackground="#2b2b3d", rowheight=23)
        style.configure("Treeview.Heading", background="#3b3b52", foreground="white",
                        font=("Arial", 10, "bold"))
        style.map("Treeview", background=[("selected", "#5e81ac")])

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg="#181825", pady=8, padx=15)
        header.pack(fill="x")
        tk.Label(header, text="ProcPulse", font=("Arial", 18, "bold"),
                 fg="#89b4fa", bg="#181825").pack(side="left")
        self.sys_label = tk.Label(header, text="", font=("Arial", 10),
                                  fg="#cdd6f4", bg="#181825")
        self.sys_label.pack(side="right")

        # Top Stats Cards
        cards = tk.Frame(self.root, bg="#1e1e2e", pady=6, padx=15)
        cards.pack(fill="x")
        self.cpu_label = tk.Label(cards, text="CPU: --%", font=("Arial", 12, "bold"),
                                  fg="#f38ba8", bg="#2b2b3d", width=35, pady=8)
        self.cpu_label.pack(side="left", expand=True, fill="x", padx=5)
        self.ram_label = tk.Label(cards, text="RAM: --%", font=("Arial", 12, "bold"),
                                  fg="#a6e3a1", bg="#2b2b3d", width=35, pady=8)
        self.ram_label.pack(side="left", expand=True, fill="x", padx=5)

        # OS Depth: Process-State Visualiser Bar
        state_frame = tk.Frame(self.root, bg="#2b2b3d", pady=6, padx=15)
        state_frame.pack(fill="x", padx=20, pady=4)
        tk.Label(state_frame, text="Process-State Visualiser:", font=("Arial", 10, "bold"),
                 fg="#cdd6f4", bg="#2b2b3d").pack(side="left", padx=(0, 12))
        self.lbl_running = tk.Label(state_frame, text="R (Running): 0", font=("Arial", 10, "bold"),
                                    fg="#a6e3a1", bg="#2b2b3d")
        self.lbl_running.pack(side="left", padx=12)
        self.lbl_sleeping = tk.Label(state_frame, text="S (Sleeping/Idle): 0", font=("Arial", 10, "bold"),
                                     fg="#89b4fa", bg="#2b2b3d")
        self.lbl_sleeping.pack(side="left", padx=12)
        self.lbl_stopped = tk.Label(state_frame, text="T (Stopped): 0", font=("Arial", 10, "bold"),
                                    fg="#f9e2af", bg="#2b2b3d")
        self.lbl_stopped.pack(side="left", padx=12)
        self.lbl_zombie = tk.Label(state_frame, text="Z (Zombie): 0", font=("Arial", 10, "bold"),
                                   fg="#f38ba8", bg="#2b2b3d")
        self.lbl_zombie.pack(side="left", padx=12)

        # Matplotlib Live Graphs
        graph_frame = tk.Frame(self.root, bg="#1e1e2e", padx=15)
        graph_frame.pack(fill="x")
        self.fig = Figure(figsize=(10, 2.0), dpi=100, facecolor="#1e1e2e")
        self.ax_cpu = self.fig.add_subplot(121)
        self.ax_ram = self.fig.add_subplot(122)
        self.canvas = FigureCanvasTkAgg(self.fig, master=graph_frame)
        self.canvas.get_tk_widget().pack(fill="x")

        # Search & Controls Bar
        ctrl = tk.Frame(self.root, bg="#1e1e2e", pady=6, padx=15)
        ctrl.pack(fill="x")
        tk.Label(ctrl, text="Search (Name/PID):", fg="white", bg="#1e1e2e",
                 font=("Arial", 10)).pack(side="left")
        self.search_var = tk.StringVar()
        tk.Entry(ctrl, textvariable=self.search_var, width=22).pack(side="left", padx=8)

        tk.Button(ctrl, text="Pause (SIGSTOP)", bg="#f9e2af", fg="black",
                  command=lambda: self.control_process("pause")).pack(side="right", padx=3)
        tk.Button(ctrl, text="Resume (SIGCONT)", bg="#a6e3a1", fg="black",
                  command=lambda: self.control_process("resume")).pack(side="right", padx=3)
        tk.Button(ctrl, text="Terminate (SIGTERM)", bg="#fab387", fg="black",
                  command=lambda: self.control_process("terminate")).pack(side="right", padx=3)
        tk.Button(ctrl, text="Kill (SIGKILL)", bg="#f38ba8", fg="black",
                  command=lambda: self.control_process("kill")).pack(side="right", padx=3)
        tk.Button(ctrl, text="Set Priority (nice)", bg="#89b4fa", fg="black",
                  command=self.change_priority).pack(side="right", padx=3)

        # Process Table
        table_frame = tk.Frame(self.root, bg="#1e1e2e", padx=15, pady=4)
        table_frame.pack(fill="both", expand=True)
        cols = ("pid", "name", "status", "cpu_percent", "memory_percent", "nice")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings")
        headers = {
            "pid": "PID", "name": "Process Name", "status": "Status (State)",
            "cpu_percent": "CPU %", "memory_percent": "RAM %", "nice": "Priority (nice)"
        }
        for c in cols:
            self.tree.heading(c, text=headers[c], command=lambda col=c: self.sort_by_column(col))
            self.tree.column(c, width=140 if c != "name" else 280, anchor="center")

        self.tree.tag_configure("stopped", foreground="#f9e2af")
        self.tree.tag_configure("running", foreground="#a6e3a1")
        self.tree.tag_configure("zombie", foreground="#f38ba8")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # OS Depth: Live Signal-Driven State Transition Log
        log_frame = tk.Frame(self.root, bg="#181825", padx=15, pady=4)
        log_frame.pack(fill="x")
        tk.Label(log_frame, text="Signal & State Transition Log:", font=("Arial", 9, "bold"),
                 fg="#89b4fa", bg="#181825").pack(anchor="w")
        self.log_box = tk.Text(log_frame, height=4, bg="#11111b", fg="#cdd6f4",
                               font=("Consolas", 9), state="disabled")
        self.log_box.pack(fill="x", pady=2)

    def log_event(self, text):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_box.config(state="normal")
        self.log_box.insert("end", f"[{ts}] {text}\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def sort_by_column(self, col):
        if self.sort_col == col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col = col
            self.sort_desc = True

    def get_selected_pid(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selection Required", "Please select a process first.")
            return None
        vals = self.tree.item(sel[0])["values"]
        return vals[0], vals[1], vals[2]

    def control_process(self, action):
        info = self.get_selected_pid()
        if info is None:
            return
        pid, name, _ = info
        reason = blocked_reason(pid)
        if reason:
            self.log_event(f"BLOCKED on PID {pid} ({name}): {reason}")
            messagebox.showwarning("Action blocked", reason)
            return
        if action == "kill" and not messagebox.askyesno(
                "Confirm SIGKILL", f"Kill PID {pid} ({name})? It cannot catch SIGKILL or save its work."):
            return
        old_state = read_state(pid)  # the table can be up to 1.5 s old
        ok, msg = send_signal_to_process(pid, action)
        if ok:
            # Signals are asynchronous: wait briefly, then log the real state.
            self.root.after(300, lambda: self.log_transition(pid, name, old_state, action, msg))
        else:
            self.log_event(f"ERROR on PID {pid}: {msg}")
            messagebox.showerror("Error", msg)

    def log_transition(self, pid, name, old_state, action, msg):
        new_state = read_state(pid)
        self.log_event(f"PID {pid} ({name}): {old_state} --[{action.upper()}]--> {new_state} | {msg}")

    def change_priority(self):
        info = self.get_selected_pid()
        if info is None:
            return
        pid, name, _ = info
        val = simpledialog.askinteger("Set Priority", f"Enter nice value for PID {pid} ({name}) [-20 to 19]:",
                                      minvalue=-20, maxvalue=19)
        if val is None:
            return
        ok, msg = set_process_priority(pid, val)
        self.log_event(f"SCHEDULING PRIORITY: {msg}")
        if not ok:
            messagebox.showerror("Error", msg)

    def update_stats(self):
        sys_info = get_system_info()
        self.sys_label.config(text=f"{sys_info['os']}  |  Host: {sys_info['node']}  |  Uptime: {sys_info['uptime']}")

        cpu = get_cpu_info()
        ram = get_memory_info()
        self.cpu_history.append(cpu["usage_percent"])
        self.ram_history.append(ram["percent"])

        self.cpu_label.config(
            text=f"CPU: {cpu['usage_percent']}%  ({cpu['physical_cores']}C / {cpu['logical_cores']}T  |  {cpu['freq']:.0f} MHz)"
        )
        self.ram_label.config(
            text=f"RAM: {ram['percent']}%  ({ram['used_gb']} GB / {ram['total_gb']} GB used  |  {ram['available_gb']} GB free)"
        )

        self.ax_cpu.clear()
        self.ax_cpu.plot(list(self.cpu_history), color="#f38ba8", linewidth=2)
        self.ax_cpu.set_title("CPU Usage (%)", color="white", fontsize=9)
        self.ax_cpu.set_ylim(0, 100)
        self.ax_cpu.set_facecolor("#2b2b3d")
        self.ax_cpu.tick_params(colors="white", labelsize=8)

        self.ax_ram.clear()
        self.ax_ram.plot(list(self.ram_history), color="#a6e3a1", linewidth=2)
        self.ax_ram.set_title("RAM Usage (%)", color="white", fontsize=9)
        self.ax_ram.set_ylim(0, 100)
        self.ax_ram.set_facecolor("#2b2b3d")
        self.ax_ram.tick_params(colors="white", labelsize=8)

        self.fig.tight_layout()
        self.canvas.draw()

        selected = self.tree.selection()
        selected_pid = self.tree.item(selected[0])["values"][0] if selected else None

        for row in self.tree.get_children():
            self.tree.delete(row)

        # Take ONE snapshot per refresh. psutil measures CPU % since the previous
        # call, so a second call a few ms later gives meaningless values.
        all_procs = list_processes("", self.sort_col, self.sort_desc)
        counts = count_states(all_procs)
        self.lbl_running.config(text=f"R (Running): {counts['R']}")
        self.lbl_sleeping.config(text=f"S (Sleeping/Idle): {counts['S']}")
        self.lbl_stopped.config(text=f"T (Stopped): {counts['T']}")
        self.lbl_zombie.config(text=f"Z (Zombie): {counts['Z']}")

        procs = filter_processes(all_procs, self.search_var.get())
        for p in procs[:150]:
            tag = ""
            if p["status"] in ("stopped", "tracing-stop"):
                tag = "stopped"
            elif p["status"] == "running":
                tag = "running"
            elif p["status"] == "zombie":
                tag = "zombie"
            item_id = self.tree.insert("", "end", values=(
                p["pid"], p["name"], p["status"], p["cpu_percent"], p["memory_percent"], p["nice"]
            ), tags=(tag,))
            if selected_pid and p["pid"] == selected_pid:
                self.tree.selection_set(item_id)

        self.root.after(1500, self.update_stats)

if __name__ == "__main__":
    root = tk.Tk()
    app = ProcPulseApp(root)
    root.mainloop()
