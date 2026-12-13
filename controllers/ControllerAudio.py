
from fastapi import APIRouter, UploadFile, File, HTTPException
from pathlib import Path

from services.file_service import guardar_audio


router = APIRouter(prefix="/audio", tags=["Audio"])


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
