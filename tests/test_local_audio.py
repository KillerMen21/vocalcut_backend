import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi import BackgroundTasks, UploadFile

from controllers import ControllerAudio
from services import file_service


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


if __name__ == "__main__":
    unittest.main()
