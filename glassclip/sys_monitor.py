"""实时系统运行状态采集（CPU / NVIDIA GPU 原生 NVML / 内存 / 每日 0 点归零持久化网络流量）"""

from __future__ import annotations

import ctypes
import datetime
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None  # type: ignore[assignment]

IS_WINDOWS = sys.platform == "win32"
CREATE_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0


@dataclass
class SystemSnapshot:
    """单次系统状态快照。"""

    cpu_percent: float = 0.0
    cpu_freq_ghz: Optional[float] = None

    gpu_available: bool = False
    gpu_name: str = "GPU"
    gpu_percent: float = 0.0
    gpu_temp_c: Optional[float] = None
    gpu_mem_used_gb: float = 0.0
    gpu_mem_total_gb: float = 0.0

    ram_percent: float = 0.0
    ram_used_gb: float = 0.0
    ram_total_gb: float = 0.0

    net_up_bps: float = 0.0
    net_down_bps: float = 0.0
    net_today_bytes: int = 0


def format_speed(bps: float) -> str:
    """格式化实时网速（B/s, K/s, M/s, G/s）。"""
    if bps < 1024:
        return f"{int(bps)} B/s"
    if bps < 1024 * 1024:
        return f"{bps / 1024:.0f} K/s" if bps >= 10 * 1024 else f"{bps / 1024:.1f} K/s"
    if bps < 1024 * 1024 * 1024:
        return f"{bps / (1024 * 1024):.1f} M/s"
    return f"{bps / (1024 * 1024 * 1024):.2f} G/s"


def format_traffic(total_bytes: int) -> str:
    """格式化累计流量（KB / MB / GB / TB）。"""
    if total_bytes < 1024 * 1024:
        return f"{total_bytes / 1024:.0f} KB"
    if total_bytes < 1024 * 1024 * 1024:
        return f"{total_bytes / (1024 * 1024):.1f} MB"
    if total_bytes < 1024 * 1024 * 1024 * 1024:
        return f"{total_bytes / (1024 * 1024 * 1024):.2f} GB"
    return f"{total_bytes / (1024 * 1024 * 1024 * 1024):.2f} TB"


class NetTrafficTracker:
    """
    网络实时速率与「今日总流量」统计器：
    - 每天本地时间 00:00 自动归零
    - 本地持久化到 net_stats.json，当天开关机/重启电脑后继续累计
    - 自动过滤回环网卡（Loopback），只统计真实网络流量
    """

    def __init__(self, data_dir: Path) -> None:
        self.stats_path = data_dir / "net_stats.json"
        self._today_str: str = self._current_date_str()
        self._today_bytes: int = 0
        self._last_boot_time: float = self._get_boot_time()
        self._last_sent: Optional[int] = None
        self._last_recv: Optional[int] = None
        self._last_ts: Optional[float] = None
        self._last_save_ts: float = 0.0

        self._load_state()

    @staticmethod
    def _current_date_str() -> str:
        return datetime.date.today().isoformat()

    @staticmethod
    def _get_boot_time() -> float:
        if psutil is None:
            return 0.0
        try:
            return float(psutil.boot_time())
        except Exception:
            return 0.0

    @staticmethod
    def _read_counters() -> Tuple[int, int]:
        if psutil is None:
            return 0, 0
        try:
            per_nic = psutil.net_io_counters(pernic=True)
            sent = 0
            recv = 0
            for name, c in per_nic.items():
                lower = name.lower()
                if "loopback" in lower or lower == "lo":
                    continue
                sent += int(c.bytes_sent)
                recv += int(c.bytes_recv)
            return sent, recv
        except Exception:
            try:
                c = psutil.net_io_counters()
                return int(c.bytes_sent), int(c.bytes_recv)
            except Exception:
                return 0, 0

    def _load_state(self) -> None:
        cur_sent, cur_recv = self._read_counters()
        cur_total = cur_sent + cur_recv
        boot_time = self._get_boot_time()

        if self.stats_path.exists():
            try:
                raw = json.loads(self.stats_path.read_text(encoding="utf-8"))
                saved_date = str(raw.get("date", ""))
                saved_today = int(raw.get("today_bytes", 0))
                saved_boot = float(raw.get("last_boot_time", 0.0))
                saved_total = int(raw.get("last_total_bytes", 0))

                if saved_date == self._today_str:
                    self._today_bytes = max(0, saved_today)
                    if (
                        abs(boot_time - saved_boot) < 10.0
                        and cur_total >= saved_total
                        and saved_total > 0
                    ):
                        self._today_bytes += cur_total - saved_total
                else:
                    self._today_bytes = 0
            except Exception:
                self._today_bytes = 0

        self._last_boot_time = boot_time
        self._last_sent = cur_sent
        self._last_recv = cur_recv
        self._last_ts = time.monotonic()
        self.save()

    def update(
        self,
        sent_override: Optional[int] = None,
        recv_override: Optional[int] = None,
        now_monotonic: Optional[float] = None,
        today_override: Optional[str] = None,
    ) -> Tuple[float, float, int]:
        today_now = today_override or self._current_date_str()
        if today_now != self._today_str:
            self._today_str = today_now
            self._today_bytes = 0
            self.save()

        if sent_override is not None and recv_override is not None:
            cur_sent, cur_recv = sent_override, recv_override
        else:
            cur_sent, cur_recv = self._read_counters()

        now_ts = now_monotonic if now_monotonic is not None else time.monotonic()

        if self._last_sent is None or self._last_recv is None or self._last_ts is None:
            self._last_sent = cur_sent
            self._last_recv = cur_recv
            self._last_ts = now_ts
            return 0.0, 0.0, self._today_bytes

        dt = max(0.05, now_ts - self._last_ts)
        d_sent = max(0, cur_sent - self._last_sent)
        d_recv = max(0, cur_recv - self._last_recv)

        self._last_sent = cur_sent
        self._last_recv = cur_recv
        self._last_ts = now_ts

        self._today_bytes += d_sent + d_recv

        if now_ts - self._last_save_ts >= 10.0:
            self.save(now_ts)

        return d_sent / dt, d_recv / dt, self._today_bytes

    def save(self, now_ts: Optional[float] = None) -> None:
        total_now = (self._last_sent or 0) + (self._last_recv or 0)
        payload = {
            "date": self._today_str,
            "today_bytes": int(self._today_bytes),
            "last_boot_time": self._last_boot_time,
            "last_total_bytes": int(total_now),
        }
        try:
            self.stats_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.stats_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            tmp.replace(self.stats_path)
            self._last_save_ts = now_ts if now_ts is not None else time.monotonic()
        except Exception:
            pass


class _NvmlUtilization(ctypes.Structure):
    _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]


class _NvmlMemory(ctypes.Structure):
    _fields_ = [
        ("total", ctypes.c_ulonglong),
        ("free", ctypes.c_ulonglong),
        ("used", ctypes.c_ulonglong),
    ]


class NvidiaGpuReader:
    """
    轻量读取 NVIDIA 显卡（GPU）的占用率、温度与显存。
    优先直连系统自带的 nvml.dll（零子进程、零闪烁、<0.2ms），失败时自动回退 nvidia-smi。
    """

    def __init__(self) -> None:
        self._nvml = None
        self._handle = None
        self._gpu_name = "RTX GPU"
        self._use_smi = False
        self._init_nvml()

    def _init_nvml(self) -> None:
        if not IS_WINDOWS:
            return
        candidates = [
            "nvml.dll",
            os.path.join(
                os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvml.dll"
            ),
            os.path.join(
                os.environ.get("ProgramFiles", r"C:\Program Files"),
                "NVIDIA Corporation",
                "NVSMI",
                "nvml.dll",
            ),
        ]
        for path in candidates:
            try:
                lib = ctypes.CDLL(path)
                if lib.nvmlInit_v2() != 0:
                    continue
                handle = ctypes.c_void_p()
                if lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(handle)) != 0:
                    lib.nvmlShutdown()
                    continue
                buf = ctypes.create_string_buffer(64)
                if lib.nvmlDeviceGetName(handle, buf, 64) == 0:
                    name = buf.value.decode("utf-8", errors="ignore").strip()
                    if name:
                        self._gpu_name = name.replace("NVIDIA GeForce ", "")
                self._nvml = lib
                self._handle = handle
                return
            except Exception:
                continue

        self._use_smi = True

    def read(self) -> Tuple[bool, str, float, Optional[float], float, float]:
        if self._nvml is not None and self._handle is not None:
            try:
                util = _NvmlUtilization()
                mem = _NvmlMemory()
                temp = ctypes.c_uint(0)

                ok_u = self._nvml.nvmlDeviceGetUtilizationRates(
                    self._handle, ctypes.byref(util)
                )
                ok_m = self._nvml.nvmlDeviceGetMemoryInfo(
                    self._handle, ctypes.byref(mem)
                )
                ok_t = self._nvml.nvmlDeviceGetTemperature(
                    self._handle, 0, ctypes.byref(temp)
                )

                gpu_pct = float(util.gpu) if ok_u == 0 else 0.0
                temp_c = float(temp.value) if ok_t == 0 else None
                used_gb = mem.used / (1024**3) if ok_m == 0 else 0.0
                total_gb = mem.total / (1024**3) if ok_m == 0 else 0.0
                return True, self._gpu_name, gpu_pct, temp_c, used_gb, total_gb
            except Exception:
                pass

        if self._use_smi and IS_WINDOWS:
            return self._read_via_smi()

        return False, "GPU", 0.0, None, 0.0, 0.0

    def _read_via_smi(self) -> Tuple[bool, str, float, Optional[float], float, float]:
        try:
            proc = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=1.5,
                creationflags=CREATE_NO_WINDOW,
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                return False, "GPU", 0.0, None, 0.0, 0.0
            first_line = proc.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in first_line.split(",")]
            if len(parts) >= 5:
                name = parts[0].replace("NVIDIA GeForce ", "")
                pct = float(parts[1])
                temp = float(parts[2])
                used_gb = float(parts[3]) / 1024.0
                total_gb = float(parts[4]) / 1024.0
                return True, name, pct, temp, used_gb, total_gb
        except Exception:
            pass
        return False, "GPU", 0.0, None, 0.0, 0.0

    def close(self) -> None:
        if self._nvml is not None:
            try:
                self._nvml.nvmlShutdown()
            except Exception:
                pass
            self._nvml = None
            self._handle = None


class SystemMonitorEngine:
    """汇总 CPU / GPU / 内存 / 网络的统一采样引擎（纯轻量零 PowerShell 探测）。"""

    def __init__(self, data_dir: Path) -> None:
        self.net_tracker = NetTrafficTracker(data_dir)
        self.gpu_reader = NvidiaGpuReader()
        if psutil is not None:
            try:
                psutil.cpu_percent(interval=None)
            except Exception:
                pass

    def sample(self) -> SystemSnapshot:
        snap = SystemSnapshot()

        if psutil is not None:
            try:
                snap.cpu_percent = float(psutil.cpu_percent(interval=None))
            except Exception:
                pass
            try:
                freq = psutil.cpu_freq()
                if freq and freq.current > 0:
                    snap.cpu_freq_ghz = freq.current / 1000.0
            except Exception:
                pass
            try:
                vm = psutil.virtual_memory()
                snap.ram_percent = float(vm.percent)
                snap.ram_used_gb = vm.used / (1024**3)
                snap.ram_total_gb = vm.total / (1024**3)
            except Exception:
                pass

        (
            snap.gpu_available,
            snap.gpu_name,
            snap.gpu_percent,
            snap.gpu_temp_c,
            snap.gpu_mem_used_gb,
            snap.gpu_mem_total_gb,
        ) = self.gpu_reader.read()

        snap.net_up_bps, snap.net_down_bps, snap.net_today_bytes = (
            self.net_tracker.update()
        )
        return snap

    def sample_network_only(self) -> None:
        """隐藏或折叠状态下仅轻量刷新今日流量计数，避免无意义读取 CPU/GPU。"""
        try:
            self.net_tracker.update()
        except Exception:
            pass

    def close(self) -> None:
        self.net_tracker.save()
        self.gpu_reader.close()
