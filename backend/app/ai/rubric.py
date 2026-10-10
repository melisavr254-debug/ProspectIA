# Rubro de evaluación de llamadas: los 3 filtros, las 5 preguntas por
# filtro y las 4 clasificaciones posibles. Antes vivían copiados a mano en
# dos lugares del backend (el esquema de function-calling en
# openrouter_provider.py y las constantes de SummaryValidator) además del
# frontend (FILTER_DEFINITIONS) — un cambio al rubro (agregar una pregunta,
# renombrar un filtro) tenía que tocarse en 2 archivos Python sin que
# ningún tipo o test cruzado lo garantizara. Esto deja un solo lugar del
# lado de Python; el frontend sigue siendo una copia deliberada en otro
# lenguaje (ver comentario en summary_validator.py).

FILTER_ORDER = ["Problema", "Preparación", "Personalidad"]
EXPECTED_FILTERS = frozenset(FILTER_ORDER)

QUESTIONS_PER_FILTER = 5
EXPECTED_QUESTION_CODES = frozenset(
    f"{group}.{number}"
    for group in range(1, len(FILTER_ORDER) + 1)
    for number in range(1, QUESTIONS_PER_FILTER + 1)
)

# Tupla (no set) para conservar este orden exacto en el esquema de
# function-calling que ve el modelo (ver openrouter_provider.py) — el
# orden ahí es solo legibilidad del prompt, pero conviene que sea estable.
ALLOWED_CLASSIFICATIONS = (
    "Green Flag",
    "Red Flag",
    "Pregunta no realizada",
    "Información insuficiente",
)
