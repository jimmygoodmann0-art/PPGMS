# Build the existing React frontend, then serve it and the Django API from one
# origin so session cookies and CSRF protections work without cross-site cookies.
FROM node:22-alpine AS frontend-build
WORKDIR /src/frontend
COPY frontend/package*.json ./
# `npm ci` needs package-lock.json to match package.json. When it does not (a dependency was added without updating the lock file),
# fall back to `npm install`, which resolves it. Run `npm install` in frontend/ once and commit the lock file to make builds exact again.
RUN npm ci || npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt
COPY backend/ ./
# The Puntland map ships as three <25 MB parts (GitHub upload limit); join them into one file and drop the parts.
RUN if ls mapdata/puntland.pmtiles.part* >/dev/null 2>&1; then cat mapdata/puntland.pmtiles.part* > mapdata/puntland.pmtiles && rm mapdata/puntland.pmtiles.part*; fi
COPY --from=frontend-build /src/frontend/dist ./frontend_dist
# The web process and the start-up commands need no write access to the image: run them as an unprivileged user.
RUN useradd --create-home --uid 10001 app && chown -R app:app /app
USER app
EXPOSE 10000
# Fast wake-up: only migrate runs before the web server starts. The idempotent seed/cleanup
# commands run in the background right after gunicorn begins listening, so the port opens in
# seconds instead of minutes. A failed migrate still stops the container (as before).
<<<<<<< HEAD
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py createcachetable && { [ -z \"$RESET_MFA_USERNAME\" ] || python manage.py reset_mfa --username \"$RESET_MFA_USERNAME\" || true; } && { ( python manage.py seed_reference_data && { [ -z \"$PPGMS_ADMIN_PASSWORD\" ] || python manage.py create_hq_admin --username \"${PPGMS_ADMIN_USERNAME:-superadmin}\" --full-name \"Super Administrator\" --role super_admin || true; } && python manage.py apply_ppg_structure --apply && python manage.py remove_legacy_structure --apply --purge && python manage.py rename_sample_data --apply && { case $(printf %s ${PPGMS_SAMPLE_MODE:-${PPGMS_DEMO_MODE:-0}} | tr A-Z a-z) in 1|true|yes|on) python manage.py seed_sample_data && python manage.py seed_test_personnel --from-env;; *) echo 'Sample mode is off: skipping sample data.';; esac; } && python manage.py report_duplicate_identities || echo 'Background seeding stopped early - see messages above' ) & exec python -m gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-10000} --workers 2 --timeout 60 --access-logfile -; }"]
=======
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py createcachetable && { [ -z \"$RESET_MFA_USERNAME\" ] || python manage.py reset_mfa --username \"$RESET_MFA_USERNAME\" || true; } && { ( python manage.py seed_reference_data && python manage.py apply_ppg_structure --apply && python manage.py remove_legacy_structure --apply --purge && python manage.py rename_sample_data --apply && { case $(printf %s ${PPGMS_SAMPLE_MODE:-${PPGMS_DEMO_MODE:-0}} | tr A-Z a-z) in 1|true|yes|on) python manage.py seed_sample_data && python manage.py seed_test_personnel --from-env;; *) echo 'Sample mode is off: skipping sample data.';; esac; } && python manage.py report_duplicate_identities || echo 'Background seeding stopped early - see messages above' ) & exec python -m gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-10000} --workers 2 --timeout 60 --access-logfile -; }"]
>>>>>>> 99d35c1647c4f40603dbb15902a94d4771d7dabe
