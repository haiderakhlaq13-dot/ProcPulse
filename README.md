# ProcPulse: Real-Time Linux System Monitor & Interactive Process Controller

An Operating Systems Lab project (Group **OS-A-08**) developed in Python for Ubuntu/Linux.

## Group Members
- **Haider Akhlaq** (F2024-0276) — CPU Monitoring Module (`cpu_monitor.py`)
- **Muhammad Ehtisham Akhtar** (F2024-0148) — Memory Monitoring Module (`memory_monitor.py`)
- **Uzair Iftikhar** (F2024-0063) — Process Management & POSIX Signals (`process_manager.py`)
- **Syed Muhammad Hassan Abdullah** (S2025-0091) — GUI Dashboard & Integration (`main.py`)

## Features
- Real-time CPU utilization, core count, frequency, and live graph
- Real-time RAM monitoring (Total, Used, Available, %) and live graph
- Reads kernel statistics backed by Linux `/proc` virtual filesystem
- Process viewer with search (Name/PID) and column sorting
- Interactive process control using POSIX signals (`SIGSTOP`, `SIGCONT`, `SIGTERM`, `SIGKILL`) and priority adjustment (`nice` values)
- Signal-driven Process-State Visualiser (`R`, `S`, `T`, `Z` live counters) & live State Transition Log

## How to Run
```bash
sudo apt update && sudo apt install python3-tk python3-psutil python3-matplotlib -y
python3 main.py
```

## Dashboard Tests
```bash
python3 test_main.py
```
Covers the search filter, state counters, blocked PIDs, and real state changes of a child
process (`SIGSTOP` -> stopped, `SIGCONT` -> sleeping, `SIGKILL` -> zombie).
