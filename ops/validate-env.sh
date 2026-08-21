#!/usr/bin/env sh
set -eu

env_file="${1:-.env}"

if [ ! -f "$env_file" ]; then
  echo "No existe $env_file. Ejecute: cp .env.example .env y cambie los secretos." >&2
  exit 1
fi

value_for() {
  key="$1"
  awk -F= -v wanted_key="$key" '$1 == wanted_key { sub(/^[^=]*=/, ""); print; exit }' "$env_file"
}

require_secure_value() {
  key="$1"
  value="$(value_for "$key")"
  if [ -z "$value" ]; then
    echo "$key no está definido en $env_file" >&2
    exit 1
  fi
  case "$value" in
    *change-this*|*climasense-admin*)
      echo "$key todavía usa un valor de ejemplo" >&2
      exit 1
      ;;
  esac
}

require_secure_value POSTGRES_PASSWORD
require_secure_value DATABASE_URL
require_secure_value JWT_SECRET
require_secure_value ADMIN_PASSWORD

jwt_secret="$(value_for JWT_SECRET)"
if [ "${#jwt_secret}" -lt 32 ]; then
  echo "JWT_SECRET debe tener al menos 32 caracteres" >&2
  exit 1
fi

echo "Configuración segura válida en $env_file"
