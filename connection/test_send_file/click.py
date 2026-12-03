# blink.py  —  SENT by the PC, RUN on the Pi
# The Pi 5 has no buzzer inside, so we blink its built-in green LED (ACT) 5 times instead.
# Needs root: start the slave with  sudo python3 pi_slave.py

import time

LED = "/sys/class/leds/ACT"                     # the green LED next to the red power LED

def write(file, value):
    with open(f"{LED}/{file}", "w") as f:       # Linux controls the LED through these files
        f.write(value)

write("trigger", "none")                        # take control (normally it blinks on SD card activity)
for i in range(5):                              # 5 fast blinks
    write("brightness", "1")                    # LED ON
    time.sleep(0.5)
    write("brightness", "0")                    # LED OFF
    time.sleep(0.5)
write("trigger", "mmc0")                        # give the LED back to the SD card activity
print("green LED blinked 5 times")              # this text goes back to the PC