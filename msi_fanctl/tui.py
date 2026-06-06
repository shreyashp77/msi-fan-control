from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Footer, Header, Label, ProgressBar, Static

from msi_fanctl.backend import MSIBackend, MSIStatus

BACKEND = MSIBackend()


class SensorGauge(Vertical):
    def __init__(self, label: str, suffix: str, max_value: int | float = 100, id: str | None = None) -> None:
        super().__init__(id=id)
        self._label = label
        self._suffix = suffix
        self._max = int(max_value)

    def compose(self) -> ComposeResult:
        yield Label(self._label, classes="gauge-label")
        yield Label("--", classes="gauge-value")
        yield ProgressBar(total=self._max, classes="gauge-bar", show_percentage=False, show_eta=False)

    def set_value(self, value: int | float) -> None:
        bar = self.query_one(ProgressBar)
        label = self.query_one(".gauge-value", Label)
        if value < 0:
            label.update("N/A")
            bar.update(progress=0)
            return
        label.update(f"{value:.0f}{self._suffix}" if isinstance(value, float) else f"{value}{self._suffix}")
        bar.update(progress=int(value))

    def set_max(self, max_value: int | float) -> None:
        if max_value > 0:
            self.query_one(ProgressBar).total = int(max_value)


class StatusPanel(Static):
    def show(self, s: MSIStatus) -> None:
        boost = "ON" if s.cooler_boost else "OFF"
        if s.charge_limit < 0:
            charge = "N/A"
        elif s.charge_limit in (0, 100):
            charge = "Full"
        else:
            charge = f"{s.charge_limit}%"
        self.update(
            f"Fan Mode:      [bold green]{s.fan_mode}[/]\n"
            f"Shift Mode:    [bold yellow]{s.shift_mode}[/]\n"
            f"Boost:         [bold]{boost}[/]\n"
            f"Webcam:        [bold]{'ON' if BACKEND.get_webcam() else 'OFF'}[/]\n"
            f"Charge Limit:  [bold]{charge}[/]\n"
            f"FW:            [dim]{s.fw_version}[/]"
        )


class ModeButton(Button):
    def __init__(self, label: str, mode_value: str) -> None:
        super().__init__(label, id=f"mode-{mode_value}")
        self.mode_value = mode_value


class ShiftButton(Button):
    def __init__(self, label: str, mode_value: str) -> None:
        super().__init__(label, id=f"shift-{mode_value}")
        self.mode_value = mode_value


class ToggleButton(Button):
    def __init__(self, action_id: str, label: str) -> None:
        super().__init__(label, id=f"toggle-{action_id}")
        self.action_id = action_id


class MSIFanTUI(App):
    TITLE = "MSI Fan Control"
    CSS = """
    Screen {
        layout: grid;
        grid-size: 2;
        grid-rows: 1fr;
    }

    #sensor-panel {
        border: solid $primary;
        height: 100%;
        padding: 0 1;
    }

    .sensor-card {
        border: solid $surface;
        padding: 0 1;
        margin-bottom: 1;
        height: auto;
    }

    #sensor-panel .gauge-label {
        text-style: bold;
        width: auto;
    }

    #sensor-panel .section-label {
        text-style: bold;
        padding: 0;
    }

    #sensor-panel .gauge-bar {
        width: 100%;
    }

    SensorGauge {
        height: 3;
    }

    .gauge-row {
        height: 3;
    }

    #control-panel {
        border: solid $secondary;
        height: 100%;
        padding: 0 1;
    }

    #status-box {
        height: 9;
        padding: 1;
        border: solid $surface;
        margin-bottom: 1;
    }

    .section-label {
        text-style: bold;
        padding-top: 1;
        padding-bottom: 0;
    }

    .button-row {
        height: 3;
        margin-bottom: 1;
    }

    .button-row Button {
        width: 1fr;
        margin: 0 1;
    }

    #toggle-row {
        height: 3;
        margin-top: 1;
    }

    #toggle-row Button {
        width: 1fr;
        margin: 0 1;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("m", "cycle_mode", "Mode"),
        Binding("s", "cycle_shift", "Shift"),
        Binding("b", "toggle_boost", "Boost"),
        Binding("w", "toggle_webcam", "Webcam"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()

        with Vertical(id="sensor-panel"):
            with Vertical(classes="sensor-card"):
                yield Label("CPU", classes="section-label")
                yield SensorGauge("Temp", "°C", max_value=100, id="cpu-temp-gauge")

            with Vertical(classes="sensor-card"):
                yield Label("GPU", classes="section-label")
                with Horizontal(classes="gauge-row"):
                    yield SensorGauge("Temp", "°C", max_value=100, id="gpu-temp-gauge")
                    yield SensorGauge("Util", "%", max_value=100, id="gpu-util-gauge")
                with Horizontal(classes="gauge-row"):
                    yield SensorGauge("PWR", "W", max_value=200, id="gpu-power-gauge")
                    yield SensorGauge("Core", "MHz", max_value=3000, id="gpu-core-gauge")
                yield SensorGauge("Mem", "MHz", max_value=8000, id="gpu-mem-gauge")

            with Vertical(classes="sensor-card"):
                yield Label("FAN", classes="section-label")
                yield SensorGauge("Speed", "%", max_value=100, id="fan-gauge")

        with Vertical(id="control-panel"):
            yield StatusPanel(id="status-box")
            yield Label("Fan Mode", classes="section-label")
            with Horizontal(classes="button-row"):
                yield ModeButton("Auto", "auto")
                yield ModeButton("Silent", "silent")
                yield ModeButton("Basic", "basic")
                yield ModeButton("Adv", "advanced")
            yield Label("Shift Mode", classes="section-label")
            with Horizontal(classes="button-row"):
                yield ShiftButton("Eco", "eco")
                yield ShiftButton("Comfort", "comfort")
                yield ShiftButton("Sport", "sport")
                yield ShiftButton("Turbo", "turbo")
            yield Label("Toggles", classes="section-label")
            with Horizontal(id="toggle-row"):
                yield ToggleButton("boost", "Boost: OFF")
                yield ToggleButton("webcam", "Webcam: OFF")
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(1, self._poll)
        self._poll()

    def _poll(self) -> None:
        s = BACKEND.get_status()

        self.query_one("#cpu-temp-gauge", SensorGauge).set_value(s.cpu_temp)
        self.query_one("#gpu-temp-gauge", SensorGauge).set_value(s.gpu_temp)
        self.query_one("#fan-gauge", SensorGauge).set_value(s.cpu_fan_speed)

        self.query_one(StatusPanel).show(s)

        current_mode = BACKEND.get_fan_mode()
        for b in self.query(ModeButton):
            b.variant = "primary" if b.mode_value == current_mode else "default"

        current_shift = BACKEND.get_shift_mode()
        for b in self.query(ShiftButton):
            b.variant = "primary" if b.mode_value == current_shift else "default"

        boost = BACKEND.get_cooler_boost()
        self.query_one("#toggle-boost", ToggleButton).label = f"Boost: {'ON' if boost else 'OFF'}"
        webcam = BACKEND.get_webcam()
        self.query_one("#toggle-webcam", ToggleButton).label = f"Webcam: {'ON' if webcam else 'OFF'}"

        g = s.gpu_stats
        if g.utilization_gpu < 0:
            self.query_one("#gpu-util-gauge", SensorGauge).set_value(-1)
            self.query_one("#gpu-power-gauge", SensorGauge).set_value(-1)
            self.query_one("#gpu-core-gauge", SensorGauge).set_value(-1)
            self.query_one("#gpu-mem-gauge", SensorGauge).set_value(-1)
        else:
            self.query_one("#gpu-util-gauge", SensorGauge).set_value(g.utilization_gpu)
            self.query_one("#gpu-power-gauge", SensorGauge).set_max(g.power_limit)
            self.query_one("#gpu-power-gauge", SensorGauge).set_value(g.power_draw)
            self.query_one("#gpu-core-gauge", SensorGauge).set_max(g.clock_graphics_max)
            self.query_one("#gpu-core-gauge", SensorGauge).set_value(g.clock_graphics)
            self.query_one("#gpu-mem-gauge", SensorGauge).set_max(g.clock_memory_max)
            self.query_one("#gpu-mem-gauge", SensorGauge).set_value(g.clock_memory)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button = event.button
        if isinstance(button, ModeButton):
            BACKEND.set_fan_mode(button.mode_value)
        elif isinstance(button, ShiftButton):
            BACKEND.set_shift_mode(button.mode_value)
        elif isinstance(button, ToggleButton):
            if button.action_id == "boost":
                BACKEND.set_cooler_boost(not BACKEND.get_cooler_boost())
            elif button.action_id == "webcam":
                BACKEND.set_webcam(not BACKEND.get_webcam())
        self._poll()

    def action_cycle_mode(self) -> None:
        modes = BACKEND.get_available_fan_modes()
        if not modes:
            return
        current = BACKEND.get_fan_mode()
        try:
            idx = modes.index(current)
            next_mode = modes[(idx + 1) % len(modes)]
        except ValueError:
            next_mode = modes[0]
        BACKEND.set_fan_mode(next_mode)
        self._poll()

    def action_cycle_shift(self) -> None:
        modes = BACKEND.get_available_shift_modes()
        if not modes:
            return
        current = BACKEND.get_shift_mode()
        try:
            idx = modes.index(current)
            next_mode = modes[(idx + 1) % len(modes)]
        except ValueError:
            next_mode = modes[0]
        BACKEND.set_shift_mode(next_mode)
        self._poll()

    def action_toggle_boost(self) -> None:
        BACKEND.set_cooler_boost(not BACKEND.get_cooler_boost())
        self._poll()

    def action_toggle_webcam(self) -> None:
        BACKEND.set_webcam(not BACKEND.get_webcam())
        self._poll()


def main() -> None:
    app = MSIFanTUI()
    app.run()


if __name__ == "__main__":
    main()
