"""Optional Arduino Uno link for the on-board LED indicator.

The application stays fully usable when the board is unplugged. Serial access
is serialized with a lock so concurrent requests cannot interleave writes.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Callable

from serial import Serial, SerialException, SerialTimeoutException

logger = logging.getLogger(__name__)

LED_ON = b"1"
LED_OFF = b"0"
DEFAULT_PORT = "COM3"
DEFAULT_BAUDRATE = 9600
DEFAULT_BOOT_DELAY_SECONDS = 2.0

SerialFactory = Callable[..., Serial]


class ArduinoService:
    """Thread-safe serial client for the scoliosis indicator LED."""

    def __init__(
        self,
        port: str | None = None,
        baudrate: int | None = None,
        timeout: float = 1.0,
        boot_delay_seconds: float | None = None,
        serial_factory: SerialFactory | None = None,
    ) -> None:
        self._port_override = port.strip() if isinstance(port, str) else None
        if self._port_override == "":
            self._port_override = None
        self._baudrate_override = baudrate
        self._timeout = timeout
        self._boot_delay_override = boot_delay_seconds
        self._serial_factory = serial_factory or Serial
        self._lock = threading.Lock()
        self._serial: Serial | None = None
        self._last_error: str | None = None
        self._state_logged: bool | None = None

    @property
    def port(self) -> str:
        if self._port_override:
            return self._port_override
        configured = os.getenv("ARDUINO_PORT", DEFAULT_PORT).strip()
        return configured or DEFAULT_PORT

    @property
    def baudrate(self) -> int:
        if self._baudrate_override is not None:
            return self._baudrate_override
        raw = os.getenv("ARDUINO_BAUDRATE", str(DEFAULT_BAUDRATE)).strip()
        try:
            value = int(raw)
        except ValueError:
            return DEFAULT_BAUDRATE
        return value if value > 0 else DEFAULT_BAUDRATE

    @property
    def boot_delay_seconds(self) -> float:
        if self._boot_delay_override is not None:
            return max(0.0, self._boot_delay_override)
        raw = os.getenv("ARDUINO_BOOT_DELAY", str(DEFAULT_BOOT_DELAY_SECONDS)).strip()
        try:
            return max(0.0, float(raw))
        except ValueError:
            return DEFAULT_BOOT_DELAY_SECONDS

    @property
    def last_error(self) -> str | None:
        with self._lock:
            return self._last_error

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._probe_unlocked()

    def connect(self) -> bool:
        """Open the port when it exists and turn the LED off. Never raises."""
        with self._lock:
            try:
                return self._open_unlocked(turn_led_off=True)
            except Exception as exc:
                self._fail_unlocked(str(exc))
                return False

    def shutdown(self) -> None:
        """Turn the LED off when the link is up, then close the port."""
        with self._lock:
            try:
                if self._is_open():
                    self._write_unlocked(LED_OFF)
                self._close_unlocked()
                if self._state_logged is True:
                    logger.info("Arduino connection closed on %s.", self.port)
                self._state_logged = False
            except Exception as exc:
                logger.warning("Arduino shutdown encountered an error: %s", exc)
                self._close_unlocked()
                self._state_logged = False

    def signal_classification(self, classification: str, *, mock: bool) -> bool:
        """Drive the LED from a classifier label.

        Mock predictions never send the positive (`1`) signal.
        """
        if mock or classification != "Scoliosis":
            return self.set_led(False)
        return self.set_led(True)

    def signal_analysis_failed(self) -> bool:
        """Turn the LED off after an analysis request that did not succeed."""
        return self.set_led(False)

    def set_led(self, on: bool) -> bool:
        """Send `1` or `0`. Reconnect once if the write fails. Never raises."""
        with self._lock:
            try:
                return self._set_led_unlocked(on)
            except Exception as exc:
                self._fail_unlocked(str(exc))
                return False

    def snapshot(self) -> dict[str, Any]:
        """Return link status, reconnecting when the board is available again."""
        with self._lock:
            try:
                connected = self._probe_unlocked()
                if not connected:
                    connected = self._open_unlocked(turn_led_off=True)
            except Exception as exc:
                self._fail_unlocked(str(exc))
                connected = False
            return {
                "arduino_connected": connected,
                "arduino_port": self.port,
                "arduino_detail": None if connected else self._last_error,
            }

    def _set_led_unlocked(self, on: bool) -> bool:
        payload = LED_ON if on else LED_OFF
        if not self._open_unlocked(turn_led_off=False):
            return False
        if self._write_unlocked(payload):
            return True
        if not self._open_unlocked(turn_led_off=False):
            return False
        return self._write_unlocked(payload)

    def _open_unlocked(self, *, turn_led_off: bool) -> bool:
        if self._probe_unlocked():
            if turn_led_off:
                return self._write_unlocked(LED_OFF)
            return True

        self._close_unlocked()
        port = self.port
        try:
            self._serial = self._serial_factory(
                port=port,
                baudrate=self.baudrate,
                timeout=self._timeout,
                write_timeout=self._timeout,
            )
        except (SerialException, SerialTimeoutException, OSError, ValueError) as exc:
            self._fail_unlocked(str(exc))
            return False

        delay = self.boot_delay_seconds
        if delay > 0:
            time.sleep(delay)

        if not self._is_open():
            self._fail_unlocked("Serial port closed during Arduino reset.")
            return False

        reset_input = getattr(self._serial, "reset_input_buffer", None)
        if reset_input is not None:
            try:
                reset_input()
            except (SerialException, SerialTimeoutException, OSError) as exc:
                self._fail_unlocked(str(exc))
                return False

        self._note_connected()
        if turn_led_off:
            return self._write_unlocked(LED_OFF)
        return True

    def _probe_unlocked(self) -> bool:
        if not self._is_open():
            return False
        try:
            _ = self._serial.in_waiting  # type: ignore[union-attr]
            return True
        except (SerialException, SerialTimeoutException, OSError) as exc:
            self._fail_unlocked(str(exc))
            return False

    def _write_unlocked(self, payload: bytes) -> bool:
        if not self._is_open():
            self._fail_unlocked("Serial port is not open.")
            return False
        try:
            written = self._serial.write(payload)  # type: ignore[union-attr]
            self._serial.flush()  # type: ignore[union-attr]
        except (SerialException, SerialTimeoutException, OSError) as exc:
            self._fail_unlocked(str(exc))
            return False
        if written not in (None, len(payload)):
            self._fail_unlocked("Incomplete write to the Arduino.")
            return False
        return True

    def _is_open(self) -> bool:
        return self._serial is not None and bool(getattr(self._serial, "is_open", False))

    def _close_unlocked(self) -> None:
        serial_port = self._serial
        self._serial = None
        if serial_port is None:
            return
        try:
            if getattr(serial_port, "is_open", False):
                serial_port.close()
        except (SerialException, OSError):
            pass

    def _note_connected(self) -> None:
        self._last_error = None
        if self._state_logged is not True:
            logger.info("Arduino connected on %s at %s baud.", self.port, self.baudrate)
        self._state_logged = True

    def _fail_unlocked(self, error: str) -> None:
        self._last_error = error
        self._close_unlocked()
        if self._state_logged is not False:
            logger.warning("Arduino unavailable on %s: %s", self.port, error)
        self._state_logged = False


_arduino_service = ArduinoService()


def get_arduino_service() -> ArduinoService:
    return _arduino_service
