# msif — MSI Laptop Fan Control

A CLI and TUI tool to control fans and system settings on MSI laptops running Linux. Uses the [msi-ec](https://github.com/BeardOverflow/msi-ec) kernel driver to talk to the laptop's embedded controller.

## Requirements

- MSI laptop with a supported EC firmware
- Linux kernel 6.5+ with the `msi-ec` module
- Python 3.10+
- `pipx` (for installation)
- `textual` (installed automatically with the package)

## Install

### Quick install

```bash
git clone https://github.com/BeardOverflow/msi-ec.git
cd msi-ec
sudo make dkms-install   # installs the kernel module
sudo reboot

# Then install msif
git clone <your-repo-url> msi-fanctl
cd msi-fanctl
./install.sh
```

### Manual steps

1. **Install the msi-ec kernel module** via DKMS (see [msi-ec docs](https://github.com/BeardOverflow/msi-ec#installation)).
2. **Install the CLI tool**:
   ```bash
   pipx install .
   ```
3. **Install the udev rule** (so writes don't need `sudo`):
   ```bash
   sudo install -m 644 99-msi-ec.rules /etc/udev/rules.d/
   sudo udevadm control --reload-rules
   sudo chown -R :wheel /sys/devices/platform/msi-ec/
   sudo chmod -R g+w /sys/devices/platform/msi-ec/
   ```
   Your user must be in the `wheel` group.

## Usage

### CLI

```
msif status                  Show full system status
msif mode [mode]             Get or set fan mode (auto, silent, basic, advanced)
msif shift-mode [m]          Get or set shift mode (eco, comfort, sport, turbo)
msif boost [on|off]          Get or set cooler boost
msif webcam [on|off]         Get or set webcam state
msif charge-limit [50|60|80|100]  Get or set battery charge limit
msif temp                    Show CPU and GPU temperatures
msif speed                   Show CPU and GPU fan speeds
msif monitor                 Live updating display (Ctrl+C to quit)
```

```bash
# Check current state
msif status

# Switch to silent mode
msif mode silent

# Enable cooler boost
msif boost on

# Limit battery charge to 80% (prolongs battery life)
msif charge-limit 80

# Live monitor temps and fan speeds
msif monitor

# One-shot temperatures
msif temp
```

### TUI

```
msif-tui              Launch the interactive terminal UI
```

A two-panel TUI with real-time sensor gauges and clickable controls.

**Left panel** — real-time gauges for CPU temp, GPU temp, and fan speed, updated every second.

**Right panel** — controls and status readouts:
- Fan mode buttons (Auto / Silent / Basic / Adv)
- Shift mode buttons (Eco / Comfort / Sport / Turbo)
- Cooler boost toggle
- Webcam toggle
- Charge limit readout
- Status display (current mode, boost, charge limit, firmware)

**Keyboard shortcuts:**

| Key | Action |
|-----|--------|
| `m` | Cycle fan mode |
| `s` | Cycle shift mode |
| `b` | Toggle cooler boost |
| `w` | Toggle webcam |
| `q` | Quit |

Mouse clicks on any button also work.

## Project structure

```
msi-fanctl/
├── msi_fanctl/
│   ├── backend.py       # Sysfs I/O layer
│   ├── cli.py           # argparse CLI
│   └── tui.py           # Textual TUI app
├── 99-msi-ec.rules      # udev rule for permissions
├── install.sh           # install script
├── PKGBUILD             # Arch Linux package
├── pyproject.toml
└── README.md
```

Dependencies: `textual` (TUI only — the CLI `msif` works without it).

## License

MIT
