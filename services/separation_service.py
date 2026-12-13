
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

_PROGRESS_PATTERN = re.compile(r"(\d+(?:\.\d+)?)%")

BASE_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = BASE_DIR / "results"
MODEL_NAME = "mdx_q"


def separar_audio(ruta_audio, archivo_id, on_progress: Callable[[float], None] | None = None):

    UUID(archivo_id)

    ruta_audio = Path(ruta_audio)

    if not ruta_audio.exists():
        raise FileNotFoundError("El archivo de audio no existe.")

    carpeta_resultados = RESULTS_DIR / archivo_id
    carpeta_resultados.mkdir(parents=True, exist_ok=True)

    comando = [
        sys.executable,
        "-m",
        "demucs",
        "--two-stems=vocals",
        "--device",
        "cpu",
        "-n",
        MODEL_NAME,
        "--segment",
        "4",
        "--out",
        str(carpeta_resultados),
        str(ruta_audio),
    ]

    proceso = subprocess.Popen(
        comando,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=1,
    )

    if proceso.stdout is None:
        proceso.kill()
        proceso.wait()
        raise RuntimeError("No se pudo leer el progreso de Demucs.")

    salida = []
    try:
        for linea in proceso.stdout:
            salida.append(linea)
            coincidencias = _PROGRESS_PATTERN.findall(linea)
            if coincidencias and on_progress is not None:
                progreso = float(coincidencias[-1])
                if 0 <= progreso <= 100:
                    on_progress(progreso)
        codigo_salida = proceso.wait()
    finally:
        if proceso.poll() is None:
            proceso.kill()
            proceso.wait()
        proceso.stdout.close()

    if codigo_salida != 0:
        raise RuntimeError("".join(salida) or "Error al separar el audio.")

    carpeta_audio = (
        carpeta_resultados
        / MODEL_NAME
        / ruta_audio.stem
    )

    ruta_voces = carpeta_audio / "vocals.wav"
    ruta_instrumental = carpeta_audio / "no_vocals.wav"

    if not ruta_voces.exists() or not ruta_instrumental.exists():
        raise FileNotFoundError(
            "No se encontraron los archivos separados."
        )

    return {
        "voces": ruta_voces,
        "instrumental": ruta_instrumental
    }
