-- =====================================================================
-- Agrega el toggle del tile "La historia" en Inicio (PostgreSQL).
--
-- Mismo patrón que los otros cinco tiles: una columna mostrar_tile_* en
-- configuracion_general.
--
-- DEFAULT TRUE: la fila que ya existe (id = 1) queda con el tile
-- visible sin tener que hacer un UPDATE aparte.
--
-- Hay que correrlo ANTES de desplegar el código nuevo: el backend pide
-- esta columna en cada lectura de la configuración general, y sin ella
-- la consulta falla (y con ella, Inicio). Al revés no hay problema: el
-- código viejo ignora la columna nueva.
--
-- IF NOT EXISTS: si se corre dos veces, la segunda no hace nada.
--
-- Cómo correrlo:
--   psql "host=... port=... user=avnadmin dbname=defaultdb sslmode=require" \
--        -v ON_ERROR_STOP=1 -f migracion_tile_historia.sql
-- =====================================================================

ALTER TABLE configuracion_general
    ADD COLUMN IF NOT EXISTS mostrar_tile_historia BOOLEAN NOT NULL DEFAULT TRUE;
