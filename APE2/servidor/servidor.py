from pathlib import Path
from datetime import datetime
import time

# Carpeta compartida ubicada fuera de servidor/ y cliente/
RUTA_CANAL = Path(__file__).resolve().parent.parent / "canal_comunicacion"
ARCHIVO_ENTRADA = RUTA_CANAL / "entrada_servidor.txt"
ARCHIVO_SALIDA = RUTA_CANAL / "salida_servidor.txt"

INTERVALO_SONDEO = 0.5  # Segundos entre revisiones periódicas


def procesar_mensaje(mensaje: str) -> str:
    """Convierte el mensaje recibido a mayúsculas.
    Alternativa para invertir el texto: return mensaje[::-1]
    """
    return mensaje.upper()


def inicializar_canal() -> None:
    """Crea la carpeta y los archivos auxiliares si no existen."""
    RUTA_CANAL.mkdir(parents=True, exist_ok=True)
    ARCHIVO_ENTRADA.touch(exist_ok=True)
    ARCHIVO_SALIDA.touch(exist_ok=True)


def leer_lineas(ruta: Path) -> list[str]:
    """Lee líneas no vacías eliminando espacios sobrantes y BOM de Windows."""
    contenido = ruta.read_text(encoding="utf-8-sig")
    return [linea.strip() for linea in contenido.splitlines() if linea.strip()]


def ejecutar_servidor() -> None:
    inicializar_canal()
    lineas_anteriores: list[str] = []
    avisado_vacio = False

    hora = datetime.now().strftime("%H:%M:%S")
    print(f"[{hora}] Servidor activo.")
    print(f"Monitoreando:   {ARCHIVO_ENTRADA}")
    print(f"Escribiendo en: {ARCHIVO_SALIDA}")
    print("Presiona Ctrl + C para detener el servidor.\n")

    try:
        while True:
            try:
                lineas_actuales = leer_lineas(ARCHIVO_ENTRADA)

                # Condición 1: manejar archivos vacíos sin fallar
                if not lineas_actuales:
                    if not avisado_vacio:
                        hora = datetime.now().strftime("%H:%M:%S")
                        print(f"[{hora}] Archivo de entrada vacío. Esperando mensajes...")
                        avisado_vacio = True
                    lineas_anteriores = []
                    time.sleep(INTERVALO_SONDEO)
                    continue

                avisado_vacio = False

                # Condición 2: no reprocesar el mismo mensaje/contenido
                if lineas_actuales == lineas_anteriores:
                    time.sleep(INTERVALO_SONDEO)
                    continue

                # Procesar únicamente las líneas nuevas si se agregaron al final
                es_append = (
                    len(lineas_anteriores) > 0
                    and len(lineas_actuales) > len(lineas_anteriores)
                    and lineas_actuales[: len(lineas_anteriores)] == lineas_anteriores
                )

                if es_append:
                    nuevos = lineas_actuales[len(lineas_anteriores) :]
                    resultados = [procesar_mensaje(m) for m in nuevos]
                    with ARCHIVO_SALIDA.open("a", encoding="utf-8") as salida:
                        for res in resultados:
                            salida.write(f"{res}\n")
                else:
                    nuevos = lineas_actuales
                    resultados = [procesar_mensaje(m) for m in nuevos]
                    with ARCHIVO_SALIDA.open("w", encoding="utf-8") as salida:
                        for res in resultados:
                            salida.write(f"{res}\n")

                for original, procesado in zip(nuevos, resultados):
                    hora = datetime.now().strftime("%H:%M:%S")
                    print(f"[{hora}] Recibido: '{original}' -> Enviado: '{procesado}'")

                lineas_anteriores = lineas_actuales

            except OSError as error:
                hora = datetime.now().strftime("%H:%M:%S")
                print(f"[{hora}] Archivo temporalmente ocupado ({error}). Reintentando...")

            time.sleep(INTERVALO_SONDEO)

    except KeyboardInterrupt:
        hora = datetime.now().strftime("%H:%M:%S")
        print(f"\n[{hora}] Servidor detenido por el usuario.")


if __name__ == "__main__":
    ejecutar_servidor()