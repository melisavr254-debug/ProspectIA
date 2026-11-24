-- 005_add_trigram_search_indexes.sql
-- list_calls() y get_stats() (ver call_repository.py) buscan con
-- ILIKE '%texto%' sobre prospect_name, phone, company, setter y
-- ai_diagnosis — un wildcard al inicio nunca usa un índice B-tree normal,
-- así que cada búsqueda es un recorrido completo de la tabla. Imperceptible
-- con pocos miles de llamadas, pero crece linealmente con el volumen.
-- pg_trgm + GIN sí indexa substrings, sin importar en qué parte del texto
-- esté la coincidencia.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX IF NOT EXISTS idx_calls_prospect_name_trgm ON calls USING gin (prospect_name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_calls_phone_trgm ON calls USING gin (phone gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_calls_company_trgm ON calls USING gin (company gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_calls_setter_trgm ON calls USING gin (setter gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_calls_ai_diagnosis_trgm ON calls USING gin (ai_diagnosis gin_trgm_ops);

COMMIT;
