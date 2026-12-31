import argparse
import json
import socket
import time

from config import BERKELEY_PORT, NODES, NODE_NAME, fmt_ts, log_line


def recv_json_line(conn: socket.socket) -> dict | None:
    buf = b""
    while b"\n" not in buf:
        chunk = conn.recv(4096)
        if not chunk:
            return None
        buf += chunk
    line = buf.split(b"\n", 1)[0]
    return json.loads(line.decode("utf-8"))


def send_json_line(conn: socket.socket, payload: dict) -> None:
    conn.sendall((json.dumps(payload) + "\n").encode("utf-8"))


def run_slave(offset: float) -> None:
    logfile = f"berkeley_{NODE_NAME}.log"
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", BERKELEY_PORT))
    srv.listen(8)
    log_line(logfile, f"[{NODE_NAME}] Esclavo Berkeley TCP activo en {BERKELEY_PORT} | offset inicial={offset:+.3f}s | hora={fmt_ts(time.time()+offset)}")

    while True:
        conn, addr = srv.accept()
        with conn:
            conn.settimeout(5.0)
            msg = recv_json_line(conn)
            if not msg:
                continue
            if msg.get("type") == "TIME_REQ":
                now_local = time.time() + offset
                resp = {
                    "algo": "BERKELEY",
                    "type": "TIME_RESP",
                    "node": NODE_NAME,
                    "time": now_local,
                    "time_human": fmt_ts(now_local),
                }
                send_json_line(conn, resp)
                log_line(logfile, f"[{NODE_NAME}] Enviada hora local al coordinador: {fmt_ts(now_local)} (offset={offset:+.3f}s)")
            elif msg.get("type") == "ADJUST":
                delta = float(msg["offset_sec"])
                old_time = time.time() + offset
                offset += delta
                new_time = time.time() + offset
                ack = {
                    "algo": "BERKELEY",
                    "type": "ADJUST_ACK",
                    "node": NODE_NAME,
                    "applied_delta": delta,
                    "new_time": new_time,
                    "new_time_human": fmt_ts(new_time),
                }
                send_json_line(conn, ack)
                log_line(logfile, f"[{NODE_NAME}] Orden recibida: \"{msg['message']}\"")
                log_line(logfile, f"[{NODE_NAME}] Hora antes={fmt_ts(old_time)} -> Hora ajustada={fmt_ts(new_time)} (nuevo offset={offset:+.3f}s)")


def run_coordinator(offset: float) -> None:
    logfile = f"berkeley_{NODE_NAME}.log"
    slaves = [n for n in sorted(NODES) if n != NODE_NAME]
    results = {NODE_NAME: {"rtt_ms": 0.0, "diff": 0.0, "raw_time": time.time() + offset}}

    log_line(logfile, f"=== [{NODE_NAME}] Coordinador Berkeley (offset inicial={offset:+.3f}s) ===")
    log_line(logfile, f"  Hora inicial {NODE_NAME}: {fmt_ts(results[NODE_NAME]['raw_time'])}")

    # 1. Consultar hora a todos los esclavos compensando RTT/2
    for slave in slaves:
        ip = NODES[slave][0]
        try:
            with socket.create_connection((ip, BERKELEY_PORT), timeout=5.0) as conn:
                conn.settimeout(5.0)
                t1 = time.time() + offset
                send_json_line(conn, {"algo": "BERKELEY", "type": "TIME_REQ", "from": NODE_NAME, "t1": t1})
                resp = recv_json_line(conn)
                t3 = time.time() + offset
                if not resp:
                    raise RuntimeError("Respuesta vacía")
                rtt = t3 - t1
                t_slave = float(resp["time"])
                t_slave_est = t_slave + (rtt / 2.0)
                diff = t_slave_est - t3
                results[slave] = {"rtt_ms": rtt * 1000.0, "diff": diff, "raw_time": t_slave}
                log_line(logfile, f"  [{slave}] hora={fmt_ts(t_slave)} | RTT={rtt*1000:.3f} ms | diff(compensado)={diff:+.6f} s")
        except Exception as exc:
            log_line(logfile, f"  [{slave}] ERROR consultando nodo: {exc}")

    # 2. Promedio democrático de los nodos disponibles (incluyendo coordinador)
    avg_diff = sum(v["diff"] for v in results.values()) / len(results)
    log_line(logfile, f"  Promedio de diferencias (offset global): {avg_diff:+.6f} s sobre {len(results)} nodos")

    # 3. Aplicar ajuste en coordinador
    old_coord = time.time() + offset
    offset += avg_diff
    new_coord = time.time() + offset
    log_line(logfile, f"  [{NODE_NAME}] Autoajuste: {avg_diff:+.6f} s | antes={fmt_ts(old_coord)} -> ahora={fmt_ts(new_coord)}")

    # 4. Difundir ajuste relativo a cada esclavo
    for slave in slaves:
        if slave not in results:
            continue
        ip = NODES[slave][0]
        adj = avg_diff - results[slave]["diff"]
        msg_text = f"Ajusta tu reloj sumando {adj:+.6f} segundos"
        try:
            with socket.create_connection((ip, BERKELEY_PORT), timeout=5.0) as conn:
                conn.settimeout(5.0)
                send_json_line(conn, {
                    "algo": "BERKELEY",
                    "type": "ADJUST",
                    "from": NODE_NAME,
                    "offset_sec": adj,
                    "message": msg_text,
                })
                ack = recv_json_line(conn)
                if ack:
                    log_line(logfile, f"  [{slave}] Enviado '{msg_text}' | ACK hora={ack['new_time_human']}")
        except Exception as exc:
            log_line(logfile, f"  [{slave}] ERROR enviando ajuste: {exc}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Algoritmo de Berkeley (TCP)")
    sub = parser.add_subparsers(dest="role", required=True)

    p_c = sub.add_parser("coordinator")
    p_c.add_argument("--offset", type=float, default=-600.0)

    p_s = sub.add_parser("slave")
    p_s.add_argument("--offset", type=float, default=0.0)

    args = parser.parse_args()
    if args.role == "coordinator":
        run_coordinator(args.offset)
    else:
        run_slave(args.offset)