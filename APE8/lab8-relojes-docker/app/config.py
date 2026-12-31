import os
from datetime import datetime, timezone
from pathlib import Path

NODES = {
    "pc1": ("192.168.1.10", 0),
    "pc2": ("192.168.1.11", 1),
    "pc3": ("192.168.1.12", 2),
    "pc4": ("192.168.1.13", 3),
    "pc5": ("192.168.1.14", 4),
}

CRISTIAN_PORT = 5001  # UDP (estilo NTP/SNTP)
BERKELEY_PORT = 5002  # TCP (maestro-esclavo fiable)
LAMPORT_PORT = 5003   # TCP (chat distribuido)
VECTOR_PORT = 5004    # UDP (fácil observación de cruce en vuelo)

NODE_NAME = os.environ.get("NODE_NAME", "pc1")
NODE_IP, NODE_INDEX = NODES[NODE_NAME]
LOG_DIR = Path("/logs")


def fmt_ts(epoch_seconds: float) -> str:
    dt = datetime.fromtimestamp(epoch_seconds, tz=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + " UTC"


def log_line(filename: str, text: str) -> None:
    print(text, flush=True)
    if LOG_DIR.exists():
        with open(LOG_DIR / filename, "a", encoding="utf-8") as f:
            f.write(text + "\n")