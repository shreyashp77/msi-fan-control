from __future__ import annotations

import argparse
import shutil
import sys
import time

from msi_fanctl.backend import MSIBackend, MSI_EC_PATH, GPUStats


def _fmt_gpu_temp(val: int) -> str:
    return f"{val}°C" if val >= 0 else "N/A"


def _fmt_gpu_speed(val: int) -> str:
    return f"{val}%" if val >= 0 else "N/A"


def cmd_status(_args) -> None:
    backend = MSIBackend()
    s = backend.get_status()

    print(f"MSI EC Fan Control — {MSI_EC_PATH}")
    print(f"  Firmware:       {s.fw_version}")
    print()
    print(f"  Fan Mode:       {s.fan_mode}")
    print(f"  Shift Mode:     {s.shift_mode}")
    print(f"  Cooler Boost:   {'ON' if s.cooler_boost else 'OFF'}")
    print()
    print(f"  CPU Temp:       {s.cpu_temp}°C")
    print(f"  CPU Fan Speed:  {s.cpu_fan_speed}%")
    print(f"  GPU Temp:       {_fmt_gpu_temp(s.gpu_temp)}")
    print(f"  GPU Fan Speed:  {_fmt_gpu_speed(s.gpu_fan_speed)}")
    print()
    if s.charge_limit < 0:
        charge = "N/A"
    elif s.charge_limit == 0:
        charge = "Full"
    elif s.charge_limit == 100:
        charge = "Full"
    else:
        charge = f"{s.charge_limit}%"
    print(f"  Charge Limit:   {charge}")
    print()
    print(f"  Available Fan Modes:   {', '.join(s.available_fan_modes)}")
    print(f"  Available Shift Modes: {', '.join(s.available_shift_modes)}")


EACCES_HELP = (
    "Run with sudo or install the udev rule:\n"
    "  sudo install -m 644 99-msi-ec.rules /etc/udev/rules.d/ \\\n"
    "  && sudo udevadm control --reload-rules"
)


def _check_write(method, *args, **kwargs):
    try:
        return method(*args, **kwargs)
    except PermissionError:
        print(f"Permission denied. {EACCES_HELP}", file=sys.stderr)
        sys.exit(1)


def cmd_mode(args) -> None:
    backend = MSIBackend()
    if args.mode:
        avail = backend.get_available_fan_modes()
        if args.mode not in avail:
            print(
                f"Invalid mode '{args.mode}'. Available: {', '.join(avail)}",
                file=sys.stderr,
            )
            sys.exit(1)
        _check_write(backend.set_fan_mode, args.mode)
    print(backend.get_fan_mode())


def cmd_shift(args) -> None:
    backend = MSIBackend()
    if args.mode:
        avail = backend.get_available_shift_modes()
        if args.mode not in avail:
            print(
                f"Invalid shift mode '{args.mode}'. Available: {', '.join(avail)}",
                file=sys.stderr,
            )
            sys.exit(1)
        _check_write(backend.set_shift_mode, args.mode)
    print(backend.get_shift_mode())


def cmd_boost(args) -> None:
    backend = MSIBackend()
    if args.set is not None:
        _check_write(backend.set_cooler_boost, args.set)
    print("on" if backend.get_cooler_boost() else "off")


def cmd_webcam(args) -> None:
    backend = MSIBackend()
    if args.set is not None:
        _check_write(backend.set_webcam, args.set)
    print("on" if backend.get_webcam() else "off")


def cmd_temp(_args) -> None:
    backend = MSIBackend()
    cpu = backend.get_cpu_temp()
    gpu = backend.get_gpu_temp()
    print(f"CPU: {cpu}°C  GPU: {_fmt_gpu_temp(gpu)}")


def cmd_speed(_args) -> None:
    backend = MSIBackend()
    cpu = backend.get_cpu_fan_speed()
    gpu = backend.get_gpu_fan_speed()
    print(f"CPU: {cpu}%  GPU: {_fmt_gpu_speed(gpu)}")


def cmd_gpu(_args) -> None:
    backend = MSIBackend()
    g = backend.get_gpu_stats()
    if g.utilization_gpu < 0:
        print("N/A (nvidia-smi not available)")
        return
    print(f"GPU Utilization:  {g.utilization_gpu}%")
    print(f"Memory Util:     {g.utilization_memory}%")
    print(f"Memory:          {g.memory_used}/{g.memory_total} MiB")
    print(f"Power Draw:      {g.power_draw} W")
    print(f"Clock Graphics:  {g.clock_graphics} MHz")
    print(f"Clock Memory:    {g.clock_memory} MHz")


def cmd_charge_limit(args) -> None:
    backend = MSIBackend()
    if args.percent is not None:
        _check_write(backend.set_charge_limit, args.percent)
    val = backend.get_charge_limit()
    if val < 0:
        print("N/A")
    elif val == 0:
        print("None (full)")
    else:
        print(f"{val}%")


def cmd_monitor(args) -> None:
    backend = MSIBackend()
    cols = shutil.get_terminal_size().columns

    try:
        while True:
            s = backend.get_status()
            gpu_temp = _fmt_gpu_temp(s.gpu_temp)
            gpu_fan = _fmt_gpu_speed(s.gpu_fan_speed)
            boost = "ON" if s.cooler_boost else "OFF"

            header = " MSI EC Fan Control "
            sep = "─" * (cols - 2)
            p = cols - 2

            lines = [
                f"┌{sep}┐",
                f"│{header:^{p}}│",
                f"├{sep}┤",
                f"│ Mode: {s.fan_mode:<8}  Shift: {s.shift_mode:<8}  Boost: {boost:<3}{' ' * (p - 38)}│",
                f"├{sep}┤",
                f"│ CPU  {s.cpu_temp:>3}°C  │  Fan  {s.cpu_fan_speed:>3}%{' ' * (p - 24)}│",
                f"│ GPU  {gpu_temp:>4}  │  Fan  {gpu_fan:>4}{' ' * (p - 24)}│",
                f"└{sep}┘",
            ]

            print("\033[H\033[J" + "\n".join(lines), end="", flush=True)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="msif",
        description="Control MSI laptop fans via the msi-ec kernel driver.",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("status", help="Show full system status")

    p_mode = sub.add_parser("mode", help="Get or set fan mode")
    p_mode.add_argument("mode", nargs="?", help="Fan mode (auto, silent, basic, advanced)")

    p_shift = sub.add_parser("shift-mode", help="Get or set shift mode", aliases=["shift_mode"])
    p_shift.add_argument("mode", nargs="?", help="Shift mode (eco, comfort, sport, turbo)")

    p_boost = sub.add_parser("boost", help="Get or set cooler boost")
    p_boost.add_argument("set", nargs="?", choices=("on", "off"), type=str, help="on or off")

    p_webcam = sub.add_parser("webcam", help="Get or set webcam state")
    p_webcam.add_argument("set", nargs="?", choices=("on", "off"), type=str, help="on or off")

    sub.add_parser("temp", help="Show CPU and GPU temperatures")

    sub.add_parser("speed", help="Show CPU and GPU fan speeds")

    sub.add_parser("gpu", help="Show detailed GPU stats (nvidia-smi)")

    p_charge = sub.add_parser("charge-limit", help="Get or set battery charge limit", aliases=["charge_limit"])
    p_charge.add_argument("percent", nargs="?", type=int, choices=(50, 60, 80, 100),
                          help="Charge limit percent (50, 60, 80, 100)")

    p_mon = sub.add_parser("monitor", help="Live monitoring (repeatedly show temps and fan speeds)")
    p_mon.add_argument("-i", "--interval", type=float, default=1.0, help="Update interval in seconds")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    if args.command in ("boost", "webcam") and args.set is not None:
        args.set = args.set == "on"

    commands = {
        "status": cmd_status,
        "mode": cmd_mode,
        "shift-mode": cmd_shift,
        "shift_mode": cmd_shift,
        "boost": cmd_boost,
        "webcam": cmd_webcam,
        "charge-limit": cmd_charge_limit,
        "charge_limit": cmd_charge_limit,
        "gpu": cmd_gpu,
        "temp": cmd_temp,
        "speed": cmd_speed,
        "monitor": cmd_monitor,
    }

    commands[args.command](args)


if __name__ == "__main__":
    main()
