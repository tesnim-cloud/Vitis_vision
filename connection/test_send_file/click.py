# click.py  —  this file is SENT by the PC and RUN on the Pi
# Makes the buzzer of the board do a short "click".
# Works with an active buzzer (just on/off) AND a passive buzzer (needs a frequency).

from gpiozero import PWMOutputDevice            # pre-installed on Raspberry Pi OS
from time import sleep

BUZZER_PIN = 18                                 # !!! CHANGE to the buzzer GPIO on the CLEANPROTECH schematic

buzzer = PWMOutputDevice(BUZZER_PIN, frequency=2000)  # 2 kHz square signal
buzzer.value = 0.5                              # 50 % duty = sound ON
sleep(0.05)                                     # 50 ms = a short click
buzzer.off()                                    # sound OFF
print("click done on GPIO", BUZZER_PIN)         # this text goes back to the PC