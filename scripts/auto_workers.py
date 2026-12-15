"""Number of worker processes for this machine: all cores but one, limited to one worker per
2 GB of available memory (peak ~1.6 GB per worker for the St. Louis cases)."""
import os

cpu = os.cpu_count() or 2
w = max(1, cpu - 1)
try:
    with open("/proc/meminfo") as f:
        info = {line.split(":")[0]: line.split()[1] for line in f}
    avail_gb = int(info.get("MemAvailable", info["MemTotal"])) / 1024 ** 2
    w = max(1, min(w, int(avail_gb // 2.0)))
except (OSError, KeyError, ValueError):
    pass
print(w)
