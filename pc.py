"""What this PC has, as far as it matters for an AI model. Nothing has to be installed for it."""
import math, os, platform, shutil, subprocess, sys
from pathlib import Path
import psutil
HIDDEN = {'creationflags': 0x08000000} if sys.platform == 'win32' else {}        # no black window on Windows

def nvidia():
    try: o = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total', '--format=csv,noheader,nounits'], capture_output=True, stdin=subprocess.DEVNULL, timeout=10, **HIDDEN).stdout.decode('utf-8', 'replace')
    except (OSError, subprocess.SubprocessError): return []
    out = []
    for l in o.splitlines():
        try: n, m = l.rsplit(',', 1); out.append((round(int(m) / 1024), n.strip(), 'nvidia'))
        except ValueError: pass
    return out

def amd_linux(root=Path('/sys/class/drm')):
    out = []
    for f in root.glob('card*/device/mem_info_vram_total'):
        try: out.append((round(int(f.read_text()) / 2**30), 'AMD graphics card', 'amd'))
        except (OSError, ValueError): pass
    return out

def amd_windows():
    import winreg
    out = []; key = r'SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
    for i in range(12):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf'{key}\{i:04}') as k:
                name = str(winreg.QueryValueEx(k, 'DriverDesc')[0]); m = winreg.QueryValueEx(k, 'HardwareInformation.qwMemorySize')[0]
                m = int.from_bytes(m, 'little') if isinstance(m, bytes) else int(m)
                if 'AMD' in name or 'Radeon' in name: out.append((round(m / 2**30), name, 'amd'))
        except (OSError, ValueError, TypeError): pass
    return out

def cards(memory):
    if sys.platform == 'darwin': return [(int(memory * .7), 'Apple chip', 'apple')] if platform.machine() == 'arm64' else []        # it shares the memory, and macOS keeps about a third for itself
    return nvidia() + [c for c in (amd_windows() if sys.platform == 'win32' else amd_linux()) if c[0] >= 4]                             # smaller ones are part of the processor

def look(folder=None):
    memory = 2 * math.ceil(psutil.virtual_memory().total / 2**31)                                                                      # as it is sold: the hardware always takes a part, so 8 GB reads as 7.1
    m, name, kind = max(cards(memory), default=(0, '', ''))
    return dict(memory=memory, cores=psutil.cpu_count(logical=False) or os.cpu_count() or 1, card=name, card_memory=m, kind=kind, disk=int(shutil.disk_usage(folder or Path.home()).free / 1e9))
