"""The Vulkan device probe, run as its own process by installer/detect.py (python -I installer/_vulkan_probe.py).

It prints one JSON line: the device list, or null. It lives apart because the ctypes walk of the loader
corrupts a driver's state on some systems (an NVIDIA driver on Windows died in the garbage collector at exit,
measured), and a subprocess that dies after printing costs the setup nothing (the Check step reads the line,
not the exit code).

    python -I installer/_vulkan_probe.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main():
    from installer import detect
    devices = detect.vulkan_devices_inprocess()
    print(json.dumps(devices))


if __name__ == '__main__':
    main()