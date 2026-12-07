# Deploy Studio17 on Render

Create a Python web service from the Django branch of Band-Project. Set the root
directory to `services/django-backend`, the build command to `sh build.sh`, the
start command to `sh start.sh`, and the health check path to `/api/scores/`.

Set `DJANGO_DEBUG=0` and generate a unique `DJANGO_SECRET_KEY` in the service
environment. Render supplies the hostname. For a custom domain, also set
`DJANGO_ALLOWED_HOSTS` to the comma-separated hostnames.

Configure `DATABASE_URL` with a persistent PostgreSQL connection string, or
attach a persistent disk and set `DJANGO_DATA_DIR` to its mount path for SQLite.
Accounts and uploaded scores live in the database. The start script applies
migrations before Gunicorn accepts requests.

After deployment, check the home page, `/admin/login/`, and `/api/scores/`.
