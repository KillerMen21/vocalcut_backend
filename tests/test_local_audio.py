import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi import BackgroundTasks, UploadFile

from controllers import ControllerAudio
from services import file_service, separation_service
from services.separation_service import _DemucsProgress


class LocalAudioTests(unittest.IsolatedAsyncioTestCase):
    async def test_upload_saves_audio_locally(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(file_service, "UPLOAD_DIR", Path(temp_dir)):
                upload = UploadFile(
                    filename="cancion.mp3",
                    file=BytesIO(b"audio data"),
                )

                saved_path = await file_service.guardar_audio(upload)

                self.assertEqual(saved_path.suffix, ".mp3")
                self.assertEqual(saved_path.read_bytes(), b"audio data")

    def test_separation_is_scheduled_for_a_local_upload(self):
        archivo_id = str(uuid4())

        with tempfile.TemporaryDirectory() as temp_dir:
            upload_dir = Path(temp_dir)
            audio_path = upload_dir / f"{archivo_id}.mp3"
            audio_path.write_bytes(b"audio data")
            tasks = BackgroundTasks()

            with (
                patch.object(ControllerAudio, "UPLOAD_DIR", upload_dir),
                patch.dict(ControllerAudio.procesamientos, {}, clear=True),
            ):
                response = ControllerAudio.iniciar_separacion(
                    archivo_id,
                    tasks,
                )

        self.assertEqual(response["estado"], "pendiente")
        self.assertEqual(len(tasks.tasks), 1)


class SeparationProgressTests(unittest.TestCase):
    def test_progress_accumulates_model_passes_without_resetting(self):
        updates = []
        progress = _DemucsProgress(44100, updates.append)
        stride = int(44100 * 4 * 0.75)
        event = {
            "state": "end",
            "models": 4,
            "model_idx_in_bag": 0,
            "segment_offset": stride * 3,
            "audio_length": 441000,
        }

        progress(event)
        first_model_complete = updates[-1]

        event["model_idx_in_bag"] = 1
        event["segment_offset"] = 0
        progress(event)

        self.assertGreater(updates[-1], first_model_complete)
        self.assertLess(updates[-1], 100)

        updates_count = len(updates)
        event["model_idx_in_bag"] = 0
        progress(event)
        self.assertEqual(len(updates), updates_count)

    def test_inference_progress_reserves_completion_for_saved_outputs(self):
        updates = []
        progress = _DemucsProgress(44100, updates.append)
        stride = int(44100 * 4 * 0.75)

        progress({
            "state": "end",
            "models": 4,
            "model_idx_in_bag": 3,
            "segment_offset": stride * 3,
            "audio_length": 441000,
        })

        self.assertEqual(updates[-1], 90.0)

    def test_processing_reports_100_only_after_separation_returns(self):
        archivo_id = str(uuid4())
        progress_snapshots = []

        def separar_audio(ruta_audio, current_id, on_progress):
            on_progress(90.0)
            progress_snapshots.append(
                ControllerAudio.procesamientos[current_id].copy()
            )
            on_progress(95.0)
            progress_snapshots.append(
                ControllerAudio.procesamientos[current_id].copy()
            )
            on_progress(99.0)
            progress_snapshots.append(
                ControllerAudio.procesamientos[current_id].copy()
            )

        with (
            patch.dict(ControllerAudio.procesamientos, {}, clear=True),
            patch.object(ControllerAudio, "separar_audio", separar_audio),
        ):
            ControllerAudio.procesar_audio(archivo_id, Path("audio.mp3"))
            resultado = ControllerAudio.procesamientos[archivo_id]

        self.assertEqual(
            [snapshot["progreso"] for snapshot in progress_snapshots],
            [90.0, 95.0, 99.0],
        )
        self.assertTrue(
            all(snapshot["estado"] == "procesando" for snapshot in progress_snapshots)
        )
        self.assertEqual(resultado["estado"], "finalizado")
        self.assertEqual(resultado["progreso"], 100.0)


class Mp3OutputTests(unittest.TestCase):
    def test_separation_saves_vocal_and_instrumental_tracks_as_mp3(self):
        import torch

        archivo_id = str(uuid4())
        progress = []

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            audio_path = root / "cancion.mp3"
            audio_path.write_bytes(b"input")
            with (
                patch("demucs.api.Separator") as separator,
                patch("demucs.api.save_audio") as save_audio,
                patch.object(separation_service, "RESULTS_DIR", root / "results"),
            ):
                separator.return_value.samplerate = 44100
                separator_instance = separator.return_value
                stems = {
                    "vocals": torch.ones(1),
                    "drums": torch.ones(1) * 2,
                }

                def separate_audio_file(_path):
                    callback = separator_instance.update_parameter.call_args.kwargs[
                        "callback"
                    ]
                    callback({
                        "state": "end",
                        "models": 1,
                        "model_idx_in_bag": 0,
                        "segment_offset": 0,
                        "audio_length": 44100,
                    })
                    return None, stems.copy()

                separator_instance.separate_audio_file.side_effect = separate_audio_file
                save_audio.side_effect = lambda _stem, path, **_kwargs: Path(path).write_bytes(
                    b"mp3"
                )

                results = separation_service.separar_audio(
                    audio_path,
                    archivo_id,
                    progress.append,
                )

                self.assertEqual(results["voces"].name, "vocals.mp3")
                self.assertEqual(results["instrumental"].name, "no_vocals.mp3")
                self.assertTrue(all(path.is_file() for path in results.values()))
                self.assertTrue(
                    all(call.kwargs["bitrate"] == 320 for call in save_audio.call_args_list)
                )
                self.assertEqual(progress, [90.0, 95.0, 99.0])

    def test_download_endpoint_returns_mp3(self):
        archivo_id = str(uuid4())

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            upload_dir = root / "uploads"
            upload_dir.mkdir()
            (upload_dir / f"{archivo_id}.mp3").write_bytes(b"original")

            result_path = (
                root
                / "results"
                / archivo_id
                / ControllerAudio.MODEL_NAME
                / archivo_id
                / "vocals.mp3"
            )
            result_path.parent.mkdir(parents=True)
            result_path.write_bytes(b"separated")

            with (
                patch.object(ControllerAudio, "BASE_DIR", root),
                patch.object(ControllerAudio, "UPLOAD_DIR", upload_dir),
                patch.dict(
                    ControllerAudio.procesamientos,
                    {archivo_id: {"estado": "finalizado"}},
                    clear=True,
                ),
            ):
                response = ControllerAudio.descargar_audio(archivo_id, "voces")

        self.assertEqual(response.media_type, "audio/mpeg")
        self.assertIn('filename="voces.mp3"', response.headers["content-disposition"])
        self.assertEqual(Path(response.path).suffix, ".mp3")


if __name__ == "__main__":
    unittest.main()
