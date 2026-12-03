# pc_send.py    run this on the MINI PC (master)


import socket                                   # built-in library for network connections

PI_IP = "192.168.10.2"                          # IP address of the Pi (slave)
PORT = 5005                                     # must be the same as in pi_server.py

client = socket.create_connection((PI_IP, PORT))  # connect to the Pi
reply = client.makefile("r")                    # to read the Pi's answers line by line
print("Connected to the Pi. Type a message and press Enter (Ctrl+C to quit).")

while True:
    message = input("> ")                       # wait for you to type something
    client.sendall((message + "\n").encode())   # send it to the Pi ("\n" = end of message)
    print("Pi says:", reply.readline().strip()) # wait for the Pi's "OK"
