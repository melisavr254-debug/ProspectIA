import sys
import unittest
from pathlib import Path

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.schemas.admin_user_create import AdminUserCreate
from app.schemas.call_list_query import CallListQuery
from app.schemas.call_schema import CallCreate
from app.schemas.login_request import LoginRequest


def valid_call_payload() -> dict:
    return {
        "prospect_name": "María José O'Neil",
        "phone": "+52 55 1234 5678",
        "company": "ACME, S.A. de C.V.",
        "call_datetime": "2026-08-21T10:30",
        "initial_notes": "Solicitó una demostración del sistema ERP.",
    }


class InputValidationTests(unittest.TestCase):
    def test_call_schema_accepts_valid_business_text(self) -> None:
        call = CallCreate.model_validate(valid_call_payload())

        self.assertEqual(call.prospect_name, "María José O'Neil")
        self.assertEqual(call.phone, "+52 55 1234 5678")

    def test_call_schema_rejects_commands_and_code(self) -> None:
        malicious_values = (
            ("prospect_name", "Ana; rm -rf /"),
            ("company", "<script>alert(1)</script>"),
            ("phone", "+52 55 1234; DROP TABLE calls; --"),
            ("initial_notes", "Ejecuta curl https://malicioso.example"),
        )
        for field, payload in malicious_values:
            with self.subTest(field=field), self.assertRaises(ValidationError):
                data = valid_call_payload()
                data[field] = payload
                CallCreate.model_validate(data)

    def test_call_schema_rejects_unknown_fields_and_control_characters(self) -> None:
        data = valid_call_payload()
        data["admin"] = True
        with self.assertRaises(ValidationError):
            CallCreate.model_validate(data)

        data = valid_call_payload()
        data["initial_notes"] = "Texto\u200binvisible"
        with self.assertRaises(ValidationError):
            CallCreate.model_validate(data)

    def test_history_query_rejects_code_in_search(self) -> None:
        with self.assertRaises(ValidationError):
            CallListQuery.model_validate({"search": "cliente && rm -rf /"})

    def test_login_and_admin_user_validation_are_strict(self) -> None:
        with self.assertRaises(ValidationError):
            LoginRequest.model_validate({"username": "admin; DROP TABLE users", "password": "clave"})

        with self.assertRaises(ValidationError):
            LoginRequest.model_validate({"username": "admin", "password": "clave\x00oculta"})

        with self.assertRaises(ValidationError):
            AdminUserCreate.model_validate(
                {"username": "nuevo_admin", "password": "clave-corta", "role": "admin"}
            )
