
import math
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

BASE_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = BASE_DIR / "results"
MODEL_NAME = "htdemucs_ft"
SEGMENT_SECONDS = 4
OVERLAP = 0.25
SHIFTS = 1
INFERENCE_PROGRESS_WEIGHT = 90.0


def _progreso_global(
    evento: dict,
    sample_rate: int,
) -> float:
    cantidad_modelos = int(evento["models"])
    indice_modelo = int(evento["model_idx_in_bag"])
    desplazamiento = int(evento["segment_offset"])
    longitud_audio = int(evento["audio_length"])

    longitud_segmento = int(sample_rate * SEGMENT_SECONDS)
    paso = int((1 - OVERLAP) * longitud_segmento)
    segmentos_por_modelo = math.ceil(longitud_audio / paso)
    segmento_actual = min(
        desplazamiento // paso + 1,
        segmentos_por_modelo,
    )

    fraccion_completada = (
        indice_modelo + segmento_actual / segmentos_por_modelo
    ) / cantidad_modelos
    return INFERENCE_PROGRESS_WEIGHT * fraccion_completada


class _DemucsProgress:
    def __init__(
        self,
        sample_rate: int,
        on_progress: Callable[[float], None],
    ):
        self.sample_rate = sample_rate
        self.on_progress = on_progress
        self.last_progress = 0.0

    def __call__(self, evento: dict) -> None:
        if evento["state"] != "end":
            return

        progreso = _progreso_global(evento, self.sample_rate)
        if progreso > self.last_progress:
            self.last_progress = progreso
            self.on_progress(progreso)


def separar_audio(ruta_audio, archivo_id, on_progress: Callable[[float], None] | None = None):

    from demucs.api import Separator, save_audio

    UUID(archivo_id)

    ruta_audio = Path(ruta_audio)

    if not ruta_audio.exists():
        raise FileNotFoundError("El archivo de audio no existe.")

    carpeta_audio = RESULTS_DIR / archivo_id / MODEL_NAME / ruta_audio.stem
    carpeta_audio.mkdir(parents=True, exist_ok=True)

    separator = Separator(
        model=MODEL_NAME,
        device="cpu",
        shifts=SHIFTS,
        split=True,
        overlap=OVERLAP,
        segment=SEGMENT_SECONDS,
        progress=False,
    )
    if on_progress is not None:
        separator.update_parameter(
            callback=_DemucsProgress(separator.samplerate, on_progress)
        )

    _, stems = separator.separate_audio_file(ruta_audio)
    vocals = stems.pop("vocals", None)
    if vocals is None:
        raise FileNotFoundError("No se encontró la pista vocal separada.")

    other_stems = iter(stems.values())
    try:
        instrumental = next(other_stems).clone()
    except StopIteration as error:
        raise FileNotFoundError(
            "No se encontraron pistas para generar el instrumental."
        ) from error

    for stem in other_stems:
        instrumental += stem

    ruta_voces = carpeta_audio / "vocals.mp3"
    ruta_instrumental = carpeta_audio / "no_vocals.mp3"

    save_audio(
        vocals,
        ruta_voces,
        samplerate=separator.samplerate,
        clip="rescale",
        bitrate=320,
        preset=2,
    )
    if on_progress is not None:
        on_progress(95.0)
    save_audio(
        instrumental,
        ruta_instrumental,
        samplerate=separator.samplerate,
        clip="rescale",
        bitrate=320,
        preset=2,
    )

    if not ruta_voces.exists() or not ruta_instrumental.exists():
        raise FileNotFoundError(
            "No se encontraron los archivos separados."
        )

    if on_progress is not None:
        on_progress(99.0)

    return {
        "voces": ruta_voces,
        "instrumental": ruta_instrumental
    }
