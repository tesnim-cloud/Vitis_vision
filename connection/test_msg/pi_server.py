# pi_server.py   run this on the RASPBERRY PI


import socket                                   # built-in library for network connections

PORT = 5005                                     # door number the PC will knock on (same on both sides)

server = socket.socket()                        # create a TCP socket
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # allows restarting the script right away
server.bind(("0.0.0.0", PORT))                  # listen on all network ports of the Pi
server.listen(1)                                # accept 1 connection at a time
print("Waiting for the mini PC...")

while True:                                     # loop forever so the PC can reconnect
    conn, addr = server.accept()                # blocks here until the PC connects
    print("Mini PC connected:", addr)
    file = conn.makefile("r")                   # lets us read the connection line by line
    for line in file:                           # each line = one message from the PC
        message = line.strip()                  # remove the "\n" at the end
        print("Received:", message)
        conn.sendall(b"OK\n")                   # tell the PC we got it
    print("Mini PC disconnected")               # loop ends when the PC closes or the cable is unplugged
    conn.close()
