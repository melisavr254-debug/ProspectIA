import io
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.audio_service import AudioService
from app.utils.validators import validate_audio_chunk, validate_audio_filename


class AudioValidationTests(unittest.TestCase):
    def test_audio_service_accepts_a_webm_file_with_matching_signature(self) -> None:
        with TemporaryDirectory() as storage:
            service = AudioService(storage_path=Path(storage))
            upload = UploadFile(
                filename="grabacion.webm",
                file=io.BytesIO(b"\x1a\x45\xdf\xa3contenido-de-audio"),
                headers=Headers({"content-type": "audio/webm"}),
            )

            metadata = service.save(upload, "llamada.webm")

            self.assertTrue(metadata.path.is_file())
            self.assertGreater(metadata.size_bytes, 0)

    def test_audio_validation_rejects_fake_content_and_filename(self) -> None:
        with self.assertRaises(HTTPException) as content_error:
            validate_audio_chunk(
                file_size=18,
                chunk=b"<script>alert(1)",
                media_type="audio/webm",
                is_first_chunk=True,
            )
        self.assertEqual(
            content_error.exception.detail,
            "El contenido del archivo no coincide con el audio declarado",
        )

        with self.assertRaises(HTTPException) as extension_error:
            validate_audio_filename("grabacion.exe", "audio/webm")
        self.assertEqual(
            extension_error.exception.detail,
            "La extensión del archivo no coincide con el tipo de audio",
        )

        with self.assertRaises(HTTPException) as filename_error:
            validate_audio_filename("../grabacion.webm", "audio/webm")
        self.assertEqual(filename_error.exception.detail, "El nombre del archivo no es válido")
