#!/bin/sh
set -e

# Ждём, пока база данных начнёт принимать подключения.
until python - <<'PY'
import os
import sys

import psycopg2

try:
    psycopg2.connect(
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ.get("POSTGRES_HOST", "db"),
        port=os.environ.get("POSTGRES_PORT", "5432"),
    ).close()
except Exception:
    sys.exit(1)
PY
do
  echo "База данных недоступна, ждём 2 секунды…"
  sleep 2
done

echo "Применяем миграции…"
python manage.py migrate --noinput

echo "Собираем статику…"
python manage.py collectstatic --noinput

if [ "${SEED_DEMO:-1}" = "1" ]; then
  echo "Наполняем базу демонстрационными данными…"
  python manage.py seed_demo
fi

if [ -n "${DJANGO_SUPERUSER_EMAIL:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
  echo "Создаём администратора ${DJANGO_SUPERUSER_EMAIL}…"
  python manage.py createsuperuser --noinput || true
fi

exec "$@"
