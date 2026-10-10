-- 004_add_token_version_and_call_index.sql
-- Dos cambios independientes, agrupados porque salieron de la misma
-- auditoría:
--
-- 1. token_version en users: permite revocar sesiones existentes sin
--    esperar a que expire el token (hasta 7 días con "recordarme"). Se
--    sube al cambiar/resetear una contraseña o desactivar una cuenta; el
--    middleware de auth la compara contra la que trae el token.
--
-- 2. Índice en calls(user_id, id DESC): list_calls() y get_stats()
--    filtran y ordenan por estas columnas en cada carga del panel/
--    historial de un setter — sin índice, es un recorrido completo de
--    la tabla que crece con el tiempo.

BEGIN;

ALTER TABLE users
ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 0;

CREATE INDEX IF NOT EXISTS idx_calls_user_id_id ON calls (user_id, id DESC);

COMMIT;
