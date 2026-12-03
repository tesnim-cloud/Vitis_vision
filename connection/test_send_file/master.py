# pc_master.py   run this on the MINI PC (master)
# start pi_slave.py on the Pi FIRST)

import socket                                   # network connections
import os                                       # file size

PI_IP = "192.168.10.2"                          # the Pi (slave)
PORT = 5005                                     # same as pi_slave.py

client = socket.create_connection((PI_IP, PORT))  # connect to the Pi
reply = client.makefile("r")                    # to read the Pi's answers
print("Connected. Type a message, or 'send click.py' to send a file. Ctrl+C to quit.")

while True:

    cmd = input("> ").strip()                   # what you type
    if cmd.startswith("send "):                 # send a file
        path = cmd[5:].strip()                  # file name after "send "
        if not os.path.isfile(path):
            print("File not found:", path)
            continue
        with open(path, "rb") as fh:
            data = fh.read()                     # whole file content
        header = f"FILE {os.path.basename(path)} {len(data)}\n"  # tells the Pi what's coming
        client.sendall(header.encode() + data)  # header + file in one go
    else:                                       # normal text message
        client.sendall((cmd + "\n").encode())
    print("Pi says:", reply.readline().strip()) # OK / SAVED / DONE exit=0 ...