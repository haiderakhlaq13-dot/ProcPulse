"""Tests for the dashboard logic in main.py. Run: python3 test_main.py"""
import os
import signal
import subprocess
import time
import unittest

from main import blocked_reason, count_states, filter_processes, read_state

PROCS = [
    {"pid": 10, "name": "bash", "status": "sleeping"},
    {"pid": 210, "name": "Python3", "status": "running"},
    {"pid": 33, "name": "sleep", "status": "stopped"},
    {"pid": 44, "name": "old", "status": "zombie"},
    {"pid": 55, "name": "kworker", "status": "idle"},
]


def wait_for_state(pid, wanted):
    """Poll for up to 2 s, because signals are not delivered instantly."""
    for _ in range(40):
        if read_state(pid) == wanted:
            break
        time.sleep(0.05)
    return read_state(pid)


class FilterTests(unittest.TestCase):
    def test_empty_search_returns_everything(self):
        self.assertEqual(filter_processes(PROCS, "  "), PROCS)

    def test_name_search_ignores_case(self):
        self.assertEqual([p["pid"] for p in filter_processes(PROCS, "PYTHON")], [210])

    def test_pid_search_matches_part_of_pid(self):
        self.assertEqual([p["pid"] for p in filter_processes(PROCS, "10")], [10, 210])

    def test_no_match(self):
        self.assertEqual(filter_processes(PROCS, "nothing"), [])


class StateTests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(count_states(PROCS), {"R": 1, "S": 2, "T": 1, "Z": 1})

    def test_real_signals_change_state(self):
        child = subprocess.Popen(["sleep", "60"])
        try:
            self.assertEqual(wait_for_state(child.pid, "sleeping"), "sleeping")
            os.kill(child.pid, signal.SIGSTOP)
            self.assertEqual(wait_for_state(child.pid, "stopped"), "stopped")
            os.kill(child.pid, signal.SIGCONT)
            self.assertEqual(wait_for_state(child.pid, "sleeping"), "sleeping")
            os.kill(child.pid, signal.SIGKILL)
            # Dead, but the parent has not called wait() yet.
            self.assertEqual(wait_for_state(child.pid, "zombie"), "zombie")
        finally:
            child.kill()
            child.wait()
        self.assertEqual(read_state(child.pid), "exited")


class SafetyTests(unittest.TestCase):
    def test_blocked_pids(self):
        self.assertIsNotNone(blocked_reason(os.getpid()))
        self.assertIsNotNone(blocked_reason(1))

    def test_normal_pid_allowed(self):
        self.assertIsNone(blocked_reason(os.getpid() + 1))


if __name__ == "__main__":
    unittest.main()
