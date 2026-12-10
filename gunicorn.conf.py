"""Gunicorn picks this file up automatically from the working directory (gunicorn >= 20.1).

Render does not read the Procfile: it runs whatever Start Command is set in the dashboard
(usually just `gunicorn greatkart.wsgi`). That left new migrations unapplied on deploy.
Applying them here, in the master process before any worker is forked, makes every deploy
self-migrating regardless of the Start Command. `migrate` is idempotent, so running it
again from the Procfile is a harmless no-op.

Set RUN_MIGRATIONS_ON_BOOT=0 to turn this off. If a migration fails the master aborts, the
new deploy is marked failed and Render keeps serving the previous working release.
"""
import os


def on_starting(server):
    if os.environ.get("RUN_MIGRATIONS_ON_BOOT", "1").strip().lower() in ("0", "false", "no", "off"):
        server.log.info("RUN_MIGRATIONS_ON_BOOT disabled; skipping migrate.")
        return
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "greatkart.settings")
    import django
    from django.core.management import call_command

    django.setup()
    server.log.info("Applying database migrations before starting workers...")
    call_command("migrate", interactive=False, verbosity=1)
    server.log.info("Migrations are up to date.")
