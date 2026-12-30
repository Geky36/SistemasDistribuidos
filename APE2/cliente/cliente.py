from pathlib import Path
import time

# El cliente solo conoce las rutas de entrada y salida (sin acoplamiento al servidor)
RUTA_CANAL = Path(__file__).resolve().parent.parent / "canal_comunicacion"
ARCHIVO_ENTRADA = RUTA_CANAL / "entrada_servidor.txt"
ARCHIVO_SALIDA = RUTA_CANAL / "salida_servidor.txt"

LATENCIA_SEGUNDOS = 2.0  # Espera que simula latencia de comunicación


def leer_lineas(ruta: Path) -> list[str]:
    """Lee las líneas no vacías del archivo si existe."""
    if not ruta.exists():
        return []
    contenido = ruta.read_text(encoding="utf-8-sig")
    return [linea.strip() for linea in contenido.splitlines() if linea.strip()]


def escribir_mensaje(mensaje: str) -> None:
    """Agrega el mensaje al final del archivo de entrada."""
    RUTA_CANAL.mkdir(parents=True, exist_ok=True)
    necesita_salto = False

    if ARCHIVO_ENTRADA.exists() and ARCHIVO_ENTRADA.stat().st_size > 0:
        contenido_previo = ARCHIVO_ENTRADA.read_text(encoding="utf-8-sig")
        necesita_salto = not contenido_previo.endswith("\n")

    with ARCHIVO_ENTRADA.open("a", encoding="utf-8") as entrada:
        if necesita_salto:
            entrada.write("\n")
        entrada.write(f"{mensaje}\n")


def ejecutar_cliente() -> None:
    print("=== CLIENTE (Comunicación por archivos) ===")
    print("Escribe 'salir' para cerrar el programa.\n")

    while True:
        mensaje = input("Ingresa tu mensaje: ").strip()

        if mensaje.lower() == "salir":
            print("Cliente finalizado.")
            break

        if not mensaje:
            print("El mensaje está vacío. Intenta nuevamente.\n")
            continue

        try:
            salidas_previas = leer_lineas(ARCHIVO_SALIDA)
            escribir_mensaje(mensaje)
        except OSError as error:
            print(f"Error al escribir en el canal: {error}\n")
            continue

        print(f"Mensaje escrito en: {ARCHIVO_ENTRADA.name}")
        print(f"Esperando respuesta ({LATENCIA_SEGUNDOS:.0f} s de latencia simulada)...")
        time.sleep(LATENCIA_SEGUNDOS)

        try:
            salidas_actuales = leer_lineas(ARCHIVO_SALIDA)
        except OSError as error:
            print(f"Error al leer el canal de salida: {error}\n")
            continue

        if salidas_actuales and salidas_actuales != salidas_previas:
            print(f"Respuesta del servidor: {salidas_actuales[-1]}\n")
        else:
            print(
                "Sin respuesta nueva en salida_servidor.txt. "
                "Verifica que el servidor esté activo o aumenta LATENCIA_SEGUNDOS.\n"
            )


if __name__ == "__main__":
    ejecutar_cliente()