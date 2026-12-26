"""CPU and GPU load and temperature for the Gem bar. Read only when the bar asks (every few seconds), no background loop."""
import ctypes, glob, os, re, subprocess, sys, threading, time

WIN, MAC = os.name == "nt", sys.platform == "darwin"
LOCK = threading.RLock()


class Cpu:
    def __init__(self):
        self.temp = next((p[:-4] + "temp1_input" for p in glob.glob("/sys/class/hwmon/hwmon*/name") if open(p).read().strip() in ("k10temp", "coretemp")), None)
        self.last = self._stat(); self.load = 0

    @staticmethod
    def _stat():
        if MAC: return 0, 0
        if WIN:
            idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3)); ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, (idle, kernel, user)))      # kernel holds the idle time too
            return (kernel.value + user.value) // 100000, idle.value // 100000
        v = [int(x) for x in open("/proc/stat").readline().split()[1:9]]
        return sum(v), v[3] + v[4]

    def read(self):
        """(load %, temperature) since the previous call."""
        if MAC: return min(99, round(100 * os.getloadavg()[0] / os.cpu_count())), 0      # the average of a minute: macOS gives the exact load only to native code
        with LOCK:
            now = self._stat(); d = now[0] - self.last[0]
            if d > 20:
                self.load = max(0, min(100, round(100 * (1 - (now[1] - self.last[1]) / d)))); self.last = now      # the kernel's iowait can run backwards
            try: return self.load, round(int(open(self.temp).read()) / 1000) if self.temp else 0
            except (OSError, ValueError): return self.load, 0      # the sensor says nothing for a moment after a sleep


class Gpu:
    """NVIDIA through its own library. Let go of after 20 s without questions, otherwise the laptop card could not go to sleep."""
    def __init__(self):
        self.lib = self.dev = self.timer = None

    def close(self):
        with LOCK:
            if self.dev:
                self.lib.nvmlShutdown(); self.dev = None

    def vram(self):
        with LOCK:
            m = (ctypes.c_ulonglong * 3)()                       # total, free, used
            if not self.read() or self.lib.nvmlDeviceGetMemoryInfo(self.dev, m) or not m[0]:
                return 99
            return min(98, round(100 * m[2] / m[0]))

    def read(self):
        with LOCK:
            try:
                if not self.dev:
                    self.lib = self.lib or ctypes.CDLL("nvml.dll" if WIN else "libnvidia-ml.so.1"); dev = ctypes.c_void_p()
                    if self.lib.nvmlInit_v2() or self.lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(dev)):
                        return None
                    self.dev = dev
                use, t = (ctypes.c_uint * 2)(), ctypes.c_uint()
                if self.lib.nvmlDeviceGetUtilizationRates(self.dev, use) or self.lib.nvmlDeviceGetTemperature(self.dev, 0, ctypes.byref(t)):
                    return None
            except (OSError, AttributeError):
                return None
            if self.timer: self.timer.cancel()
            self.timer = threading.Timer(20, self.close); self.timer.daemon = True; self.timer.start()
            return use[0], t.value


def memory(gpu):
    """RAM % * 100 + video memory % (99 = unknown)."""
    if WIN:
        m = (ctypes.c_ulong * 16)(64); ctypes.windll.kernel32.GlobalMemoryStatusEx(m); return min(98, m[1]) * 100 + gpu.vram()
    if MAC:
        t = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout; page = int(re.search(r"page size of (\d+)", t)[1]); free = sum(int(re.search(rf"Pages {k}:\s+(\d+)", t)[1]) for k in ("free", "inactive", "speculative"))
        return min(98, round(100 - 100 * free * page / os.sysconf("SC_PHYS_PAGES") / os.sysconf("SC_PAGE_SIZE"))) * 100 + gpu.vram()
    m = {k: int(v.split()[0]) for k, v in (l.split(":", 1) for l in open("/proc/meminfo"))}
    return min(98, round(100 * (1 - m["MemAvailable"] / m["MemTotal"]))) * 100 + gpu.vram()
