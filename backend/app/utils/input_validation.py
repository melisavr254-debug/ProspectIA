"""Server-side validation rules for every user-controlled text value."""

from __future__ import annotations

import re
import unicodedata


_CONTROL_OR_FORMAT_CHARACTER = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060\ufeff]"
)
_DANGEROUS_TEXT_PATTERNS = (
    re.compile(
        r"<\s*/?\s*(?:script|iframe|object|embed|svg|img|link|meta|base|form)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:javascript|vbscript|data)\s*:", re.IGNORECASE),
    re.compile(r"(?:`[^`]*`|\$\([^)]*\)|\{\{|\}\}|<%)"),
    re.compile(r"\.\.[\\/]"),
    re.compile(
        r"(?:^|[;&|]\s*|\s)(?:sudo|rm|curl|wget|bash|sh|zsh|fish|"
        r"powershell|cmd(?:\.exe)?|python(?:3)?|node|php|perl|chmod|chown)\b",
        re.IGNORECASE,
    ),
    re.compile(r"(?:&&|\|\|)"),
    re.compile(
        r"\b(?:drop|truncate|alter|create)\s+(?:table|database|schema|user)\b|"
        r"\b(?:union\s+select|delete\s+from|insert\s+into|update\s+\w+\s+set)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:eval|exec|system|os\.system|subprocess)\s*\(|"
        r"(?:^|\s)(?:import\s+\w+|from\s+\w+\s+import\b)|<\?php",
        re.IGNORECASE,
    ),
)
_PHONE_ALLOWED_CHARACTERS = re.compile(r"^[0-9 +().-]+$")
_USERNAME_PATTERN = re.compile(
    r"^(?:[A-Za-z0-9][A-Za-z0-9_.-]{2,49}|"
    r"[A-Za-z0-9][A-Za-z0-9_.-]{1,48}@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+)$"
)


def normalize_and_reject_dangerous_text(value: str, field_name: str) -> str:
    """Normalize text and reject control characters and executable payload syntax."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} debe ser texto")

    normalized = unicodedata.normalize("NFC", value).strip()
    if not normalized:
        raise ValueError(f"{field_name} no puede estar vacío")
    if _CONTROL_OR_FORMAT_CHARACTER.search(normalized):
        raise ValueError(f"{field_name} contiene caracteres no permitidos")
    if any(pattern.search(normalized) for pattern in _DANGEROUS_TEXT_PATTERNS):
        raise ValueError(f"{field_name} contiene código o comandos no permitidos")
    return normalized


def validate_person_name(value: str, field_name: str) -> str:
    value = normalize_and_reject_dangerous_text(value, field_name)
    if not all(
        character in " .'-" or unicodedata.category(character).startswith(("L", "M"))
        for character in value
    ):
        raise ValueError(f"{field_name} solo admite letras, espacios, puntos, guiones y apóstrofes")
    if not any(unicodedata.category(character).startswith("L") for character in value):
        raise ValueError(f"{field_name} debe contener al menos una letra")
    return value


def validate_company_name(value: str) -> str:
    value = normalize_and_reject_dangerous_text(value, "La empresa")
    allowed_punctuation = " .,&'()/-"
    if not all(
        character in allowed_punctuation
        or character.isascii() and character.isdigit()
        or unicodedata.category(character).startswith(("L", "M"))
        for character in value
    ):
        raise ValueError("La empresa contiene caracteres no permitidos")
    if not any(character.isalnum() for character in value):
        raise ValueError("La empresa debe contener letras o números")
    return value


def validate_phone_number(value: str) -> str:
    value = normalize_and_reject_dangerous_text(value, "El teléfono")
    if not _PHONE_ALLOWED_CHARACTERS.fullmatch(value):
        raise ValueError("El teléfono solo admite dígitos y los separadores +, espacio, (), punto o guion")
    if value.count("+") > 1 or "+" in value and not value.startswith("+"):
        raise ValueError("El signo + solo puede aparecer al inicio del teléfono")

    digit_count = sum(character.isdigit() for character in value)
    if not 7 <= digit_count <= 15:
        raise ValueError("El teléfono debe contener entre 7 y 15 dígitos")
    return value


def validate_optional_free_text(value: str | None, field_name: str) -> str | None:
    if value is None:
        return None
    return normalize_and_reject_dangerous_text(value, field_name)


def validate_search_text(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    return normalize_and_reject_dangerous_text(value, "El texto de búsqueda")


def validate_username(value: str) -> str:
    value = normalize_and_reject_dangerous_text(value, "El usuario")
    if not _USERNAME_PATTERN.fullmatch(value):
        raise ValueError(
            "El usuario debe tener entre 3 y 50 caracteres y puede ser un nombre de usuario o un correo electrónico válido"
        )
    return value


def validate_password(value: str) -> str:
    # Sin mínimo de longitud aquí a propósito: login_request.py también
    # usa esta regla para validar el formato de la contraseña al iniciar
    # sesión, y esa sí debe aceptar cualquier contraseña que ya exista en
    # la base (creada antes de que existiera esta regla, o por otra vía),
    # no solo las que cumplen el mínimo actual. El mínimo de 12
    # caracteres se exige en cada lugar donde se CREA o CAMBIA una
    # contraseña (los schemas de creación de usuario y cambio/reseteo, y
    # scripts/create_admin.py), no aquí.
    if not isinstance(value, str):
        raise ValueError("La contraseña debe ser texto")
    if not value:
        raise ValueError("La contraseña no puede estar vacía")
    if _CONTROL_OR_FORMAT_CHARACTER.search(value):
        raise ValueError("La contraseña contiene caracteres no permitidos")
    return value
