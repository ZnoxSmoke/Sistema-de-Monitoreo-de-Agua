#!/bin/sh
# Crea, en el primer arranque, las bases separadas de la de desarrollo (agua_dev):
#   - POSTGRES_TEST_DB:  pruebas automáticas del backend (pytest).
#   - POSTGRES_SIM_DB:   API levantada para el simulador y el generador del ESP32.
#   - POSTGRES_BANCO_DB: banco de pruebas con recipientes pequeños (perfil `banco`).
# Así nunca se mezclan con la base que usará el tinaco real.
set -e

for db in "${POSTGRES_TEST_DB:-agua_test}" "${POSTGRES_SIM_DB:-agua_sim}" "${POSTGRES_BANCO_DB:-agua_banco}"; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    -c "CREATE DATABASE \"$db\" OWNER \"$POSTGRES_USER\";"
done
