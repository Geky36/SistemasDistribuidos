import argparse
import fcntl
import json
import socket
import time
from pathlib import Path

from config import NODES, NODE_INDEX, NODE_NAME, VECTOR_PORT, log_line

N = len(NODES)
LOCK_FILE = Path("/tmp/vector.lock")
STATE_FILE = Path(f"/tmp/vector_{NODE_NAME}.json")


def _reset_vector() -> None:
    with open(LOCK_FILE, "a+", encoding="utf-8") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            STATE_FILE.write_text(json.dumps([0] * N), encoding="utf-8")
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def _read_vec() -> list[int]:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [0] * N


def _step_local() -> tuple[list[int], list[int]]:
    with open(LOCK_FILE, "a+", encoding="utf-8") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            before = _read_vec()
            after = list(before)
            after[NODE_INDEX] += 1
            STATE_FILE.write_text(json.dumps(after), encoding="utf-8")
            return before, after
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def _step_receive(recv_vec: list[int]) -> tuple[list[int], list[int], list[int]]:
    with open(LOCK_FILE, "a+", encoding="utf-8") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            before = _read_vec()
            merged = [max(before[i], recv_vec[i]) for i in range(N)]
            after = list(merged)
            after[NODE_INDEX] += 1
            STATE_FILE.write_text(json.dumps(after), encoding="utf-8")
            return before, merged, after
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def comparar_vectores(a: list[int], b: list[int]) -> str:
    a_le_b = all(x <= y for x, y in zip(a, b))
    b_le_a = all(y <= x for x, y in zip(a, b))
    if a_le_b and b_le_a:
        return "IGUALES (a == b)"
    if a_le_b:
        return "CAUSAL (a -> b)"
    if b_le_a:
        return "CAUSAL (b -> a)"
    return "CONCURRENTES (a || b)"


def run_listen() -> None:
    logfile = f"vector_{NODE_NAME}.log"
    _reset_vector()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", VECTOR_PORT))
    log_line(logfile, f"[{NODE_NAME}] Vectores de Tiempo UDP activo en {VECTOR_PORT} | W inicial = {[0]*N}")

    last_recv: tuple[str, list[int]] | None = None
    while True:
        data, _ = sock.recvfrom(4096)
        msg = json.loads(data.decode("utf-8"))
        v_rec = [int(x) for x in msg["vector"]]
        before, merged, after = _step_receive(v_rec)
        log_line(
            logfile,
            f"[RECV] {msg['from']} -> {NODE_NAME} | msg=\"{msg['text']}\" | "
            f"V_rec={v_rec} | W_antes={before} | max={merged} | W_final={after}",
        )
        if last_recv is not None:
            rel = comparar_vectores(last_recv[1], v_rec)
            log_line(
                logfile,
                f"  [RELACIÓN vs recepción previa] ({last_recv[0]}: {last_recv[1]}) vs "
                f"({msg['from']}: {v_rec}) => {rel}",
            )
        last_recv = (msg["from"], v_rec)


def run_send(dest: str, text: str, delay_sec: float) -> None:
    logfile = f"vector_{NODE_NAME}.log"
    if dest not in NODES:
        raise SystemExit(f"Destino inválido: {dest}. Usa uno de {list(NODES)}")
    before, after = _step_local()
    payload = {
        "algo": "VECTOR_CLOCK",
        "from": NODE_NAME,
        "to": dest,
        "vector": after,
        "text": text,
    }
    if delay_sec > 0:
        log_line(logfile, f"[IN-FLIGHT] Reteniendo paquete {NODE_NAME}->{dest} por {delay_sec:.2f}s (V={after})")
        time.sleep(delay_sec)
    ip = NODES[dest][0]
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.sendto(json.dumps(payload).encode("utf-8"), (ip, VECTOR_PORT))
    sock.close()
    log_line(logfile, f"[SEND] {NODE_NAME} -> {dest} | msg=\"{text}\" | W_antes={before} -> V_enviado={after}")


def run_local(desc: str) -> None:
    logfile = f"vector_{NODE_NAME}.log"
    before, after = _step_local()
    log_line(logfile, f"[LOCAL] {NODE_NAME} | \"{desc}\" | W_antes={before} -> W_final={after}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Vectores de Tiempo (UDP)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("listen")

    p_s = sub.add_parser("send")
    p_s.add_argument("dest")
    p_s.add_argument("text")
    p_s.add_argument("--delay", type=float, default=0.0)

    p_l = sub.add_parser("local")
    p_l.add_argument("desc")

    args = parser.parse_args()
    if args.cmd == "listen":
        run_listen()
    elif args.cmd == "send":
        run_send(args.dest, args.text, args.delay)
    else:
        run_local(args.desc)