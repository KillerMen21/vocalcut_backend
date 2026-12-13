
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pathlib import Path
from uuid import UUID

from services.file_service import guardar_audio
from services.separation_service import MODEL_NAME, separar_audio


router = APIRouter(prefix="/audio", tags=["Audio"])

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"

procesamientos = {}


def procesar_audio(archivo_id, ruta_audio):

    procesamientos[archivo_id] = {
        "estado": "procesando",
        "mensaje": "Cargando el modelo y preparando el audio.",
        "progreso": 0.0,
    }

    def actualizar_progreso(progreso):
        resultado = procesamientos.get(archivo_id)
        if resultado is not None and resultado["estado"] == "procesando":
            resultado["progreso"] = min(max(float(progreso), 0.0), 99.0)
            if progreso < 90:
                resultado["mensaje"] = f"Separando audio... {progreso:.0f}%"
            elif progreso < 95:
                resultado["mensaje"] = "Preparando los archivos MP3."
            elif progreso < 99:
                resultado["mensaje"] = "Codificando la pista instrumental en MP3."
            else:
                resultado["mensaje"] = "Validando las pistas generadas."

    try:
        separar_audio(ruta_audio, archivo_id, on_progress=actualizar_progreso)

        procesamientos[archivo_id] = {
            "estado": "finalizado",
            "mensaje": "Audio separado correctamente.",
            "progreso": 100.0,
        }

    except Exception as error:
        progreso = procesamientos.get(archivo_id, {}).get("progreso", 0.0)
        procesamientos[archivo_id] = {
            "estado": "error",
            "mensaje": str(error),
            "progreso": progreso,
        }


@router.get("/estado")
def estado():
    return {
        "mensaje": "El controlador de audio está funcionando"
    }


@router.post("/subir")
async def subir_audio(archivo: UploadFile = File(...)):

    extension = Path(archivo.filename or "").suffix.lower()

    if extension != ".mp3":
        raise HTTPException(
            status_code=400,
            detail="Solo se permiten archivos MP3."
        )

    ruta = await guardar_audio(archivo)

    return {
        "mensaje": "Audio recibido correctamente.",
        "archivo_id": ruta.stem,
        "nombre": archivo.filename
    }


@router.post("/separar/{archivo_id}")
def iniciar_separacion(
    archivo_id: str,
    background_tasks: BackgroundTasks
):

    try:
        UUID(archivo_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Identificador de archivo inválido."
        )

    ruta_audio = UPLOAD_DIR / f"{archivo_id}.mp3"

    if not ruta_audio.exists():
        raise HTTPException(
            status_code=404,
            detail="No se encontró el archivo de audio."
        )

    resultado = procesamientos.get(archivo_id)

    if resultado is not None and resultado["estado"] in [
        "pendiente",
        "procesando",
        "finalizado"
    ]:
        raise HTTPException(
            status_code=409,
            detail="Este audio ya fue solicitado o procesado."
        )

    procesamientos[archivo_id] = {
        "estado": "pendiente",
        "mensaje": "La separación está pendiente.",
        "progreso": 0.0,
    }

    background_tasks.add_task(
        procesar_audio,
        archivo_id,
        ruta_audio
    )

    return {
        "archivo_id": archivo_id,
        "estado": "pendiente",
        "mensaje": "La separación ha sido solicitada."
    }


@router.get("/estado/{archivo_id}")
def consultar_separacion(archivo_id: str):

    try:
        UUID(archivo_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Identificador de archivo inválido."
        )

    resultado = procesamientos.get(archivo_id)

    if resultado is None:
        raise HTTPException(
            status_code=404,
            detail="No se encontró información del procesamiento."
        )

    return resultado


@router.get("/descargar/{archivo_id}/{tipo}")
def descargar_audio(archivo_id: str, tipo: str):

    try:
        UUID(archivo_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Identificador de archivo inválido."
        )

    if tipo not in ["voces", "instrumental"]:
        raise HTTPException(
            status_code=400,
            detail="Tipo de audio inválido."
        )

    resultado = procesamientos.get(archivo_id)

    if resultado is None or resultado["estado"] != "finalizado":
        raise HTTPException(
            status_code=409,
            detail="El audio todavía no está disponible."
        )

    nombre_audio = UPLOAD_DIR / f"{archivo_id}.mp3"

    if not nombre_audio.exists():
        raise HTTPException(
            status_code=404,
            detail="No se encontró el archivo original."
        )

    carpeta_audio = (
        BASE_DIR
        / "results"
        / archivo_id
        / MODEL_NAME
        / nombre_audio.stem
    )

    nombre_resultado = "vocals.mp3" if tipo == "voces" else "no_vocals.mp3"

    ruta_resultado = carpeta_audio / nombre_resultado

    if not ruta_resultado.exists():
        raise HTTPException(
            status_code=404,
            detail="No se encontró el resultado solicitado."
        )

    return FileResponse(
        path=ruta_resultado,
        media_type="audio/mpeg",
        filename=f"{tipo}.mp3"
    )
