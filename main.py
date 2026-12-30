import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from collections import deque

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from cpu_monitor import get_cpu_info, get_system_info
from memory_monitor import get_memory_info
from process_manager import list_processes, send_signal_to_process, set_process_priority

class ProcPulseApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ProcPulse - Real-Time Linux System Monitor & Process Controller")
        self.root.geometry("1100x720")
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
                        fieldbackground="#2b2b3d", rowheight=24)
        style.configure("Treeview.Heading", background="#3b3b52", foreground="white",
                        font=("Arial", 10, "bold"))
        style.map("Treeview", background=[("selected", "#5e81ac")])

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg="#181825", pady=10, padx=15)
        header.pack(fill="x")
        tk.Label(header, text="ProcPulse", font=("Arial", 18, "bold"),
                 fg="#89b4fa", bg="#181825").pack(side="left")
        self.sys_label = tk.Label(header, text="", font=("Arial", 10),
                                  fg="#cdd6f4", bg="#181825")
        self.sys_label.pack(side="right")

        # Top Stats Cards
        cards = tk.Frame(self.root, bg="#1e1e2e", pady=10, padx=15)
        cards.pack(fill="x")

        self.cpu_label = tk.Label(cards, text="CPU: --%", font=("Arial", 13, "bold"),
                                  fg="#f38ba8", bg="#2b2b3d", width=35, pady=10)
        self.cpu_label.pack(side="left", expand=True, fill="x", padx=5)

        self.ram_label = tk.Label(cards, text="RAM: --%", font=("Arial", 13, "bold"),
                                  fg="#a6e3a1", bg="#2b2b3d", width=35, pady=10)
        self.ram_label.pack(side="left", expand=True, fill="x", padx=5)

        # Matplotlib Live Graphs
        graph_frame = tk.Frame(self.root, bg="#1e1e2e", padx=15)
        graph_frame.pack(fill="x")

        self.fig = Figure(figsize=(10, 2.2), dpi=100, facecolor="#1e1e2e")
        self.ax_cpu = self.fig.add_subplot(121)
        self.ax_ram = self.fig.add_subplot(122)
        self.canvas = FigureCanvasTkAgg(self.fig, master=graph_frame)
        self.canvas.get_tk_widget().pack(fill="x")

        # Search & Controls Bar
        ctrl = tk.Frame(self.root, bg="#1e1e2e", pady=10, padx=15)
        ctrl.pack(fill="x")

        tk.Label(ctrl, text="Search (Name/PID):", fg="white", bg="#1e1e2e",
                 font=("Arial", 10)).pack(side="left")
        self.search_var = tk.StringVar()
        tk.Entry(ctrl, textvariable=self.search_var, width=25).pack(side="left", padx=8)

        tk.Button(ctrl, text="Pause (SIGSTOP)", bg="#f9e2af", fg="black",
                  command=lambda: self.control_process("pause")).pack(side="right", padx=4)
        tk.Button(ctrl, text="Resume (SIGCONT)", bg="#a6e3a1", fg="black",
                  command=lambda: self.control_process("resume")).pack(side="right", padx=4)
        tk.Button(ctrl, text="Terminate (SIGTERM)", bg="#fab387", fg="black",
                  command=lambda: self.control_process("terminate")).pack(side="right", padx=4)
        tk.Button(ctrl, text="Kill (SIGKILL)", bg="#f38ba8", fg="black",
                  command=lambda: self.control_process("kill")).pack(side="right", padx=4)
        tk.Button(ctrl, text="Set Priority (nice)", bg="#89b4fa", fg="black",
                  command=self.change_priority).pack(side="right", padx=4)

        # Process Table
        table_frame = tk.Frame(self.root, bg="#1e1e2e", padx=15, pady=5)
        table_frame.pack(fill="both", expand=True)

        cols = ("pid", "name", "status", "cpu_percent", "memory_percent", "nice")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings")
        headers = {
            "pid": "PID", "name": "Process Name", "status": "Status",
            "cpu_percent": "CPU %", "memory_percent": "RAM %", "nice": "Priority (nice)"
        }
        for c in cols:
            self.tree.heading(c, text=headers[c], command=lambda col=c: self.sort_by_column(col))
            self.tree.column(c, width=140 if c != "name" else 280, anchor="center")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Status Bar
        self.status_bar = tk.Label(self.root, text="Ready.", bd=1, relief="sunken",
                                   anchor="w", bg="#181825", fg="#cdd6f4", padx=10)
        self.status_bar.pack(fill="x", side="bottom")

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
        return self.tree.item(sel[0])["values"][0]

    def control_process(self, action):
        pid = self.get_selected_pid()
        if pid is None:
            return
        ok, msg = send_signal_to_process(pid, action)
        self.status_bar.config(text=msg)
        if not ok:
            messagebox.showerror("Error", msg)

    def change_priority(self):
        pid = self.get_selected_pid()
        if pid is None:
            return
        val = simpledialog.askinteger("Set Priority", f"Enter nice value for PID {pid} (-20 to 19):",
                                      minvalue=-20, maxvalue=19)
        if val is None:
            return
        ok, msg = set_process_priority(pid, val)
        self.status_bar.config(text=msg)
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
        self.ax_cpu.set_title("CPU Usage (%)", color="white", fontsize=10)
        self.ax_cpu.set_ylim(0, 100)
        self.ax_cpu.set_facecolor("#2b2b3d")
        self.ax_cpu.tick_params(colors="white", labelsize=8)

        self.ax_ram.clear()
        self.ax_ram.plot(list(self.ram_history), color="#a6e3a1", linewidth=2)
        self.ax_ram.set_title("RAM Usage (%)", color="white", fontsize=10)
        self.ax_ram.set_ylim(0, 100)
        self.ax_ram.set_facecolor("#2b2b3d")
        self.ax_ram.tick_params(colors="white", labelsize=8)

        self.fig.tight_layout()
        self.canvas.draw()

        selected = self.tree.selection()
        selected_pid = self.tree.item(selected[0])["values"][0] if selected else None

        for row in self.tree.get_children():
            self.tree.delete(row)

        procs = list_processes(self.search_var.get(), self.sort_col, self.sort_desc)
        for p in procs[:150]:
            item_id = self.tree.insert("", "end", values=(
                p["pid"], p["name"], p["status"], p["cpu_percent"], p["memory_percent"], p["nice"]
            ))
            if selected_pid and p["pid"] == selected_pid:
                self.tree.selection_set(item_id)

        self.root.after(1500, self.update_stats)

if __name__ == "__main__":
    root = tk.Tk()
    app = ProcPulseApp(root)
    root.mainloop()
