
from pathlib import Path
from uuid import uuid4


BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"


async def guardar_audio(archivo):
    UPLOAD_DIR.mkdir(exist_ok=True)

    nombre_archivo = f"{uuid4()}.mp3"
    ruta_archivo = UPLOAD_DIR / nombre_archivo

    with open(ruta_archivo, "wb") as destino:
        while True:
            contenido = await archivo.read(1024 * 1024)

            if not contenido:
                break

            destino.write(contenido)

    return ruta_archivo
