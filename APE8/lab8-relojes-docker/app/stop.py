import os
import signal
import sys

if len(sys.argv) < 2:
    raise SystemExit("Uso: python3 /app/stop.py <nombre_script>")

target = sys.argv[1].encode("utf-8")
me = os.getpid()
detenidos = 0

for pid_str in os.listdir("/proc"):
    if not pid_str.isdigit():
        continue
    pid = int(pid_str)
    if pid in (1, me):
        continue
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            cmd = f.read()
        if target in cmd:
            os.kill(pid, signal.SIGTERM)
            print(f"Detenido PID {pid} ({sys.argv[1]})")
            detenidos += 1
    except OSError:
        pass

if detenidos == 0:
    print(f"No había procesos activos coincidiendo con {sys.argv[1]}")
