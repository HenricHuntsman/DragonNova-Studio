#!/usr/bin/env python3
"""DragonNova Studio — system profile detection.

Detects the host hardware and picks engine defaults tuned for THIS machine.
Everything is auto-detected; nothing is hardcoded to a different box.
"""
import os
import re
import platform
import subprocess


def _sh(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def detect():
    s = {}
    # CPU
    try:
        with open("/proc/cpuinfo") as f:
            info = f.read()
    except Exception:
        info = ""
    m = re.search(r"model name\s*:\s*(.+)", info)
    s["cpu_model"] = m.group(1).strip() if m else platform.processor() or "unknown"
    s["nproc"] = os.cpu_count() or 1
    flags = set()
    for line in info.splitlines():
        if line.startswith("flags") or line.startswith("Features"):
            flags = set(line.split(":", 1)[1].split())
            break
    s["avx2"] = "avx2" in flags
    s["fma"] = "fma" in flags
    m = re.search(r"cpu MHz\s*:\s*([0-9.]+)", info)
    s["cpu_mhz"] = float(m.group(1)) if m else 0.0
    # Memory
    try:
        with open("/proc/meminfo") as f:
            mi = f.read()
        s["ram_gib"] = round(int(re.search(r"MemTotal:\s*(\d+)", mi).group(1)) / 1024 / 1024, 1)
    except Exception:
        s["ram_gib"] = 0.0
    # GPU (NVIDIA)
    q = _sh(["nvidia-smi", "--query-gpu=name,compute_cap,memory.total,driver_version",
             "--format=csv,noheader"])
    if q:
        parts = [p.strip() for p in q.splitlines()[0].split(",")]
        s["gpu"] = parts[0]
        s["gpu_cc"] = parts[1] if len(parts) > 1 else "?"
        s["vram_mib"] = parts[2] if len(parts) > 2 else "?"
        s["driver"] = parts[3] if len(parts) > 3 else "?"
        # SM120 = Blackwell (RTX 50xx). The GPU kernel pack targets this.
        s["gpu_sm120"] = s["gpu_cc"].startswith("12.")
    else:
        s["gpu"] = "none"; s["gpu_cc"] = "?"; s["vram_mib"] = "?"; s["driver"] = "?"; s["gpu_sm120"] = False
    # OS
    try:
        with open("/etc/os-release") as f:
            osr = f.read()
        s["os"] = re.search(r'PRETTY_NAME="?([^"\n]+)"?', osr).group(1)
    except Exception:
        s["os"] = platform.platform()
    s["kernel"] = platform.release()
    # Best thread count: memory-bound small model -> min(nproc, 4), prefer 4.
    s["threads"] = min(s["nproc"], 4) if s["nproc"] >= 4 else max(1, s["nproc"])
    return s


if __name__ == "__main__":
    import json
    print(json.dumps(detect(), indent=2))