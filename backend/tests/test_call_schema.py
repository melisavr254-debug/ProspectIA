import pytest
from pydantic import ValidationError

from app.schemas.call_schema import CallUpdate


def test_explicit_null_prospect_name_is_rejected_instead_of_crashing():
    # La columna es NOT NULL — antes, un null explícito llegaba hasta la
    # base de datos y tronaba con un 500 crudo en vez de un 422 claro.
    with pytest.raises(ValidationError):
        CallUpdate(prospect_name=None)


def test_explicit_null_phone_clears_it_like_an_empty_string():
    call = CallUpdate(phone=None)
    assert call.phone == ""


def test_omitting_prospect_name_entirely_is_fine():
    # Un PUT parcial que no toca prospect_name en absoluto no debe
    # confundirse con mandar null — exclude_unset en el service es lo que
    # distingue "no vino" de "vino en null".
    call = CallUpdate(phone="5512345678")
    assert "prospect_name" not in call.model_fields_set
