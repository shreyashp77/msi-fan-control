from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

MSI_EC_PATH = Path("/sys/devices/platform/msi-ec")


@dataclass
class MSIStatus:
    fan_mode: str
    available_fan_modes: list[str]
    shift_mode: str
    available_shift_modes: list[str]
    cooler_boost: bool
    cpu_temp: int
    cpu_fan_speed: int
    gpu_temp: int
    gpu_fan_speed: int
    fw_version: str
    charge_limit: int
    gpu_stats: GPUStats | None = None


@dataclass
class GPUStats:
    utilization_gpu: int = -1
    utilization_memory: int = -1
    power_draw: float = -1.0
    power_limit: float = -1.0
    clock_graphics: int = -1
    clock_memory: int = -1
    clock_graphics_max: int = -1
    clock_memory_max: int = -1
    memory_used: int = -1
    memory_total: int = -1


class MSIBackend:
    def __init__(self, base_path: Path = MSI_EC_PATH):
        self.base = base_path
        if not self.base.exists():
            raise FileNotFoundError(
                f"msi-ec sysfs interface not found at {base_path}. "
                "Ensure the msi-ec kernel module is loaded:\n"
                "  sudo modprobe msi-ec"
            )

    def _read(self, *parts: str) -> str:
        return self.base.joinpath(*parts).read_text().strip()

    def _write(self, value: str, *parts: str) -> None:
        self.base.joinpath(*parts).write_text(value + "\n")

    def _read_int(self, *parts: str) -> int:
        raw = self._read(*parts)
        try:
            return int(raw)
        except ValueError:
            return -1

    def _read_bool(self, *parts: str) -> bool:
        return self._read(*parts) == "on"

    def _write_bool(self, on: bool, *parts: str) -> None:
        self._write("on" if on else "off", *parts)

    def get_fan_mode(self) -> str:
        return self._read("fan_mode")

    def set_fan_mode(self, mode: str) -> None:
        self._write(mode, "fan_mode")

    def get_available_fan_modes(self) -> list[str]:
        return self._read("available_fan_modes").splitlines()

    def get_shift_mode(self) -> str:
        return self._read("shift_mode")

    def set_shift_mode(self, mode: str) -> None:
        self._write(mode, "shift_mode")

    def get_available_shift_modes(self) -> list[str]:
        return self._read("available_shift_modes").splitlines()

    def get_cooler_boost(self) -> bool:
        return self._read_bool("cooler_boost")

    def set_cooler_boost(self, on: bool) -> None:
        self._write_bool(on, "cooler_boost")

    def get_cpu_temp(self) -> int:
        return self._read_int("cpu", "realtime_temperature")

    def get_cpu_fan_speed(self) -> int:
        return self._read_int("cpu", "realtime_fan_speed")

    def get_gpu_temp(self) -> int:
        temp = self._read_int("gpu", "realtime_temperature")
        if temp > 0:
            return temp
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"],
                capture_output=True, text=True, timeout=2,
            )
            if result.returncode == 0 and result.stdout.strip():
                val = int(result.stdout.strip())
                if val > 0:
                    return val
        except (FileNotFoundError, ValueError, subprocess.TimeoutExpired, OSError):
            pass
        return -1

    def get_gpu_fan_speed(self) -> int:
        speed = self._read_int("gpu", "realtime_fan_speed")
        if speed > 0:
            return speed
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=fan.speed", "--format=csv,noheader"],
                capture_output=True, text=True, timeout=2,
            )
            if result.returncode == 0 and result.stdout.strip():
                val = result.stdout.strip()
                if val != "[N/A]":
                    return int(val)
        except (FileNotFoundError, ValueError, subprocess.TimeoutExpired, OSError):
            pass
        return -1

    @staticmethod
    def _parse_nvsmi_field(val: str) -> str:
        return val.strip().removeprefix("[").removesuffix("]").strip()

    def get_gpu_stats(self) -> GPUStats:
        try:
            result = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=utilization.gpu,utilization.memory,power.draw,power.limit,clocks.current.graphics,clocks.current.memory,clocks.max.graphics,clocks.max.memory,memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True, text=True, timeout=2,
            )
            if result.returncode != 0:
                return GPUStats()
            parts = [self._parse_nvsmi_field(p) for p in result.stdout.strip().split(",")]
            if len(parts) < 10:
                return GPUStats()
            stats = GPUStats()

            def _int(v: str, default: int = -1) -> int:
                try:
                    return int(v)
                except (ValueError, TypeError):
                    return default

            def _float(v: str, default: float = -1.0) -> float:
                try:
                    return float(v)
                except (ValueError, TypeError):
                    return default

            stats.utilization_gpu = _int(parts[0])
            stats.utilization_memory = _int(parts[1])
            stats.power_draw = _float(parts[2])
            stats.power_limit = _float(parts[3])
            stats.clock_graphics = _int(parts[4])
            stats.clock_memory = _int(parts[5])
            stats.clock_graphics_max = _int(parts[6])
            stats.clock_memory_max = _int(parts[7])
            stats.memory_used = _int(parts[8])
            stats.memory_total = _int(parts[9])
            return stats
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            return GPUStats()

    def get_webcam(self) -> bool:
        return self._read_bool("webcam")

    def set_webcam(self, on: bool) -> None:
        self._write_bool(on, "webcam")

    def get_fn_key(self) -> bool:
        return self._read_bool("fn_key")

    def set_fn_key(self, on: bool) -> None:
        self._write_bool(on, "fn_key")

    def get_win_key(self) -> bool:
        return self._read_bool("win_key")

    def set_win_key(self, on: bool) -> None:
        self._write_bool(on, "win_key")

    def get_fw_version(self) -> str:
        return self._read("fw_version")

    CHARGE_LIMIT_PATH = Path("/sys/class/power_supply/BAT1/charge_control_end_threshold")

    def get_charge_limit(self) -> int:
        try:
            val = int(self.CHARGE_LIMIT_PATH.read_text().strip())
            return val
        except (FileNotFoundError, ValueError, OSError):
            return -1

    def set_charge_limit(self, percent: int) -> None:
        if percent not in (50, 60, 80, 100):
            raise ValueError(f"Invalid charge limit: {percent}. Use 50, 60, 80, or 100.")
        self.CHARGE_LIMIT_PATH.write_text(f"{percent}\n")

    def get_status(self) -> MSIStatus:
        return MSIStatus(
            fan_mode=self.get_fan_mode(),
            available_fan_modes=self.get_available_fan_modes(),
            shift_mode=self.get_shift_mode(),
            available_shift_modes=self.get_available_shift_modes(),
            cooler_boost=self.get_cooler_boost(),
            cpu_temp=self.get_cpu_temp(),
            cpu_fan_speed=self.get_cpu_fan_speed(),
            gpu_temp=self.get_gpu_temp(),
            gpu_fan_speed=self.get_gpu_fan_speed(),
            fw_version=self.get_fw_version(),
            charge_limit=self.get_charge_limit(),
            gpu_stats=self.get_gpu_stats(),
        )
