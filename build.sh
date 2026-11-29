#!/usr/bin/env bash
# Exit immediately if any command fails
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate
python manage.py sync_live_jobs --limit 20 || true
