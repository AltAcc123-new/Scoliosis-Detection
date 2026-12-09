"""Keep pytest off the physical Arduino.

The application defaults to COM3. Forcing an unavailable port name here means
the suite never opens a connected board or changes the LED.
"""

import os

os.environ["ARDUINO_PORT"] = "COM_UNAVAILABLE_TEST"
os.environ["ARDUINO_BOOT_DELAY"] = "0"
