#!/usr/bin/env bash
# Tarea repetible: levanta la imagen ya construida y comprueba la regla de alerta.
set -euo pipefail
IMAGEN="${1:-rack01-servicio:local}"
NOMBRE=rack01-simulado
URL=http://127.0.0.1:8010
trap 'docker rm -f "$NOMBRE" >/dev/null 2>&1 || true' EXIT

docker run -d --name "$NOMBRE" -p 127.0.0.1:8010:8000 "$IMAGEN" >/dev/null
for _ in $(seq 1 20); do
  curl -fsS "$URL/salud" 2>/dev/null && break
  sleep 1
done
echo

probar() { # id, temperatura, texto esperado en la respuesta
  local cuerpo respuesta
  cuerpo=$(printf '{"lectura_id":"%s","equipo_id":"RACK-01","temperatura_c":%s,"fecha_hora":"2026-12-01T10:00:00-05:00"}' "$1" "$2")
  respuesta=$(curl -fsS "$URL/api/lecturas" -H 'Content-Type: application/json' -d "$cuerpo")
  echo "$2 grados: $respuesta"
  grep -q "$3" <<<"$respuesta"
}
probar DEP-1 30.0 '"alerta":false'
probar DEP-2 31.2 '"incidente_id":"INC-001"'
echo "Despliegue simulado correcto: $IMAGEN"
