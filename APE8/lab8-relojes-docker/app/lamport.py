import argparse
import fcntl
import json
import socket
from pathlib import Path

from config import LAMPORT_PORT, NODES, NODE_NAME, log_line

LOCK_FILE = Path("/tmp/lamport.lock")
STATE_FILE = Path(f"/tmp/lamport_{NODE_NAME}.txt")


def _update_clock(recv_clock: int | None = None) -> tuple[int, int]:
    """Actualiza el reloj lógico de forma atómica entre listen y send."""
    with open(LOCK_FILE, "a+", encoding="utf-8") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            try:
                old_val = int(STATE_FILE.read_text(encoding="utf-8").strip())
            except FileNotFoundError:
                old_val = 0
            if recv_clock is None:
                new_val = old_val + 1
            else:
                new_val = max(old_val, recv_clock) + 1
            STATE_FILE.write_text(str(new_val), encoding="utf-8")
            return old_val, new_val
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def _reset_clock() -> None:
    with open(LOCK_FILE, "a+", encoding="utf-8") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            STATE_FILE.write_text("0", encoding="utf-8")
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def run_listen() -> None:
    logfile = f"lamport_{NODE_NAME}.log"
    _reset_clock()
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", LAMPORT_PORT))
    srv.listen(16)
    log_line(logfile, f"[{NODE_NAME}] Chat Lamport TCP escuchando en {LAMPORT_PORT} | L inicial = 0")

    while True:
        conn, addr = srv.accept()
        with conn:
            conn.settimeout(5.0)
            data = b""
            while b"\n" not in data:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                data += chunk
            if not data:
                continue
            msg = json.loads(data.split(b"\n", 1)[0].decode("utf-8"))
            recv_l = int(msg["lamport"])
            old_l, new_l = _update_clock(recv_l)
            log_line(
                logfile,
                f"[RECV] {msg['from']} -> {NODE_NAME} | msg=\"{msg['text']}\" | "
                f"L_rec={recv_l} | L_antes={old_l} -> L_nuevo=max({old_l},{recv_l})+1={new_l}",
            )


def run_send(dest: str, text: str) -> None:
    logfile = f"lamport_{NODE_NAME}.log"
    if dest not in NODES:
        raise SystemExit(f"Destino inválido: {dest}. Usa uno de {list(NODES)}")
    old_l, new_l = _update_clock(None)
    payload = {
        "algo": "LAMPORT",
        "from": NODE_NAME,
        "to": dest,
        "lamport": new_l,
        "text": text,
    }
    ip = NODES[dest][0]
    with socket.create_connection((ip, LAMPORT_PORT), timeout=5.0) as conn:
        conn.sendall((json.dumps(payload) + "\n").encode("utf-8"))
    log_line(
        logfile,
        f"[SEND] {NODE_NAME} -> {dest} | msg=\"{text}\" | L_antes={old_l} -> L_enviado={new_l}",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Relojes Lógicos de Lamport (TCP)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("listen")
    p_s = sub.add_parser("send")
    p_s.add_argument("dest")
    p_s.add_argument("text")

    args = parser.parse_args()
    if args.cmd == "listen":
        run_listen()
    else:
        run_send(args.dest, args.text)