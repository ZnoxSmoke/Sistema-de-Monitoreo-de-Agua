#!/bin/sh
# Crea, en el primer arranque, las bases que solo contienen datos ficticios:
#   - POSTGRES_TEST_DB: pruebas automáticas del backend (pytest).
#   - POSTGRES_SIM_DB:  API levantada para el simulador del ESP32.
# Así nunca se mezclan con la base de desarrollo que usará el hardware real.
set -e

for db in "${POSTGRES_TEST_DB:-agua_test}" "${POSTGRES_SIM_DB:-agua_sim}"; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    -c "CREATE DATABASE \"$db\" OWNER \"$POSTGRES_USER\";"
done
