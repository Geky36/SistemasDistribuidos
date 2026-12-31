import argparse
import json
import socket
import time

from config import CRISTIAN_PORT, NODE_NAME, fmt_ts, log_line


def run_server(offset: float) -> None:
    logfile = f"cristian_{NODE_NAME}.log"
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", CRISTIAN_PORT))
    log_line(logfile, f"[{NODE_NAME}] Servidor Cristian UDP activo en puerto {CRISTIAN_PORT} (offset={offset:+.3f}s)")

    while True:
        data, addr = sock.recvfrom(4096)
        req = json.loads(data.decode("utf-8"))
        # PC1 responde lo más pronto posible con su hora actual (t2)
        t2 = time.time() + offset
        resp = {
            "algo": "CRISTIAN",
            "type": "TIME_RESP",
            "from": NODE_NAME,
            "to": req.get("from", "desconocido"),
            "t1_client": req.get("t1"),
            "t2": t2,
            "t2_human": fmt_ts(t2),
        }
        sock.sendto(json.dumps(resp).encode("utf-8"), addr)
        log_line(logfile, f"[{NODE_NAME}] Req de {req.get('from')} ({addr[0]}) -> enviado t2={fmt_ts(t2)}")


def run_client(server_ip: str, offset: float) -> None:
    logfile = f"cristian_{NODE_NAME}.log"
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(5.0)

    t1 = time.time() + offset
    req = {
        "algo": "CRISTIAN",
        "type": "TIME_REQ",
        "from": NODE_NAME,
        "t1": t1,
        "t1_human": fmt_ts(t1),
    }
    sock.sendto(json.dumps(req).encode("utf-8"), (server_ip, CRISTIAN_PORT))

    data, _ = sock.recvfrom(4096)
    t3 = time.time() + offset
    t_real_ref = time.time()  # Solo para medir el error residual en el laboratorio
    resp = json.loads(data.decode("utf-8"))
    t2 = float(resp["t2"])

    rtt = t3 - t1
    delay = rtt / 2.0
    nuevo_tiempo = t2 + delay
    ajuste = nuevo_tiempo - t3
    nuevo_offset = offset + ajuste
    error_residual_ms = (nuevo_tiempo - t_real_ref) * 1000.0

    log_line(logfile, f"=== [{NODE_NAME}] Resultado Cristian ===")
    log_line(logfile, f"  Offset inicial (desfase) : {offset:+.3f} s")
    log_line(logfile, f"  t1 (envío cliente)       : {t1:.6f} ({fmt_ts(t1)})")
    log_line(logfile, f"  t2 (hora servidor PC1)   : {t2:.6f} ({fmt_ts(t2)})")
    log_line(logfile, f"  t3 (recepción cliente)   : {t3:.6f} ({fmt_ts(t3)})")
    log_line(logfile, f"  RTT = t3 - t1            : {rtt * 1000:.3f} ms")
    log_line(logfile, f"  Delay = RTT / 2          : {delay * 1000:.3f} ms")
    log_line(logfile, f"  Nuevo_Tiempo = t2+Delay  : {nuevo_tiempo:.6f} ({fmt_ts(nuevo_tiempo)})")
    log_line(logfile, f"  Ajuste aplicado          : {ajuste:+.6f} s (nuevo offset={nuevo_offset:+.6f} s)")
    log_line(logfile, f"  Error residual vs PC1*   : {error_residual_ms:+.3f} ms (*asumiendo PC1 en offset=0)")
    sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Algoritmo de Cristian (UDP)")
    sub = parser.add_subparsers(dest="role", required=True)

    p_srv = sub.add_parser("server")
    p_srv.add_argument("--offset", type=float, default=0.0)

    p_cli = sub.add_parser("client")
    p_cli.add_argument("--server", default="192.168.1.10")
    p_cli.add_argument("--offset", type=float, default=-300.0)

    args = parser.parse_args()
    if args.role == "server":
        run_server(args.offset)
    else:
        run_client(args.server, args.offset)