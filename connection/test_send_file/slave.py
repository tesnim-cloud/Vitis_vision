# pi_slave.py  —  run this on the RASPBERRY PI (slave)
# Receives text messages OR files from the mini PC.
# When it receives a .py file: saves it, runs it, sends the result back to the PC.
# Run:  python3 pi_slave.py

import socket                                   # network connections
import subprocess                               # to run the received script
import os                                       # folders and paths

PORT = 5005                                     # same port as the PC
MASTER_IP = "192.168.10.1"                      # only accept files from the mini PC (safety)
SAVE_DIR = os.path.expanduser("~/received")     # received files go in /home/bebl/received
os.makedirs(SAVE_DIR, exist_ok=True)            # create the folder if it doesn't exist

server = socket.socket()                        # create a TCP socket
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # allows restarting right away
server.bind(("0.0.0.0", PORT))                  # listen on all network ports
server.listen(1)                                # 1 connection at a time
print("Slave ready, waiting for the master...")

while True:
    conn, addr = server.accept()                # wait for the PC
    print("Master connected:", addr)
    f = conn.makefile("rb")                     # read the connection in binary (files can be anything)
    while True:
        header = f.readline()                   # first line = what is coming
        if not header:                          # empty = PC disconnected
            break
        header = header.decode().strip()

        if header.startswith("FILE "):          # format: "FILE <name> <size>"
            _, name, size = header.split(" ")
            data = f.read(int(size))            # read exactly <size> bytes = the file content
            if addr[0] != MASTER_IP and addr[0] != "127.0.0.1":
                conn.sendall(b"REFUSED: not the master\n")  # someone else on the cable -> no
                continue
            path = os.path.join(SAVE_DIR, os.path.basename(name))  # basename = no "../" tricks
            with open(path, "wb") as out:
                out.write(data)                 # save the file
            print(f"File received: {path} ({size} bytes)")

            if name.endswith(".py"):            # a Python script -> run it
                print("Running it...")
                result = subprocess.run(["python3", path], capture_output=True,
                                        text=True, timeout=30)  # max 30 s
                output = (result.stdout + result.stderr).strip().replace("\n", " | ")
                print("Result:", output)
                conn.sendall(f"DONE exit={result.returncode} {output}\n".encode())
            else:
                conn.sendall(b"SAVED\n")        # not a script -> just saved
        else:                                   # normal text message
            print("Received:", header)
            conn.sendall(b"OK\n")
    print("Master disconnected")
    conn.close()