import socket, subprocess, sys

for port in range(8000, 8016):
    s = socket.socket()
    s.settimeout(0.3)
    res = s.connect_ex(('127.0.0.1', port))
    s.close()
    if res == 0:
        print(f"Port {port} is in use. Terminating owning process...")
        subprocess.run(["powershell", "-NoProfile", "-Command",
            f"(Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue).OwningProcess | ForEach-Object {{ taskkill /F /PID $_ }}"],
            capture_output=True)

print("Ports checked and cleared.")
