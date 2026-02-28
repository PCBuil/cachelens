# CacheLens

CacheLens is a micro-SaaS to inspect Cloudflare cache behavior for public URLs.

## Features
- URL inspection for cache status, TTL hints, and Cloudflare header decoding.
- Heuristic reasons for HIT/MISS/BYPASS and actionable fixes.
- Free unlimited usage.
- Admin log viewer (`/admin`) with env-protected access.

## Project Structure
```
cachelens/
  app/
    __init__.py
    main.py
    config.py
    db.py
    models.py
    inspector.py
    limiter.py
    templates/
      base.html
      index.html
      result.html
      about.html
      admin.html
    static/
      app.css
      app.js
  tests/
    test_inspector.py
  Dockerfile
  docker-compose.yml
  requirements.txt
  .env.example
  README.md
```

## Local Setup
1. Create venv and install deps:
```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Configure env:
```bash
copy .env.example .env
```

3. Run Flask dev server:
```bash
flask --app app.main run --debug
```

4. Run gunicorn:
```bash
gunicorn app.main:app
```

5. Run tests:
```bash
python -m unittest discover -s tests
```

## Admin Access
- URL param: `/admin?password=YOUR_ADMIN_PASSWORD`
- Or HTTP Basic Auth with any username + password set to `ADMIN_PASSWORD`.

## Docker
1. Build and run:
```bash
docker compose up --build
```
2. App URL:
- `http://localhost:8000`

## Apache2 + mod_wsgi (Cloudflare Tunnel origin)
1. Install Apache and mod_wsgi:
```bash
sudo apt update
sudo apt install -y apache2 libapache2-mod-wsgi-py3
```

2. Install app dependencies into project venv:
```bash
cd /var/www/cachelens
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. Ensure Apache can write the SQLite DB:
```bash
sudo chown -R www-data:www-data /var/www/cachelens
```

4. Enable Apache modules and site config:
```bash
sudo a2enmod wsgi headers rewrite
sudo cp /var/www/cachelens/deploy/apache2/cachelens.siliconpulse.net.conf /etc/apache2/sites-available/
sudo a2ensite cachelens.siliconpulse.net.conf
sudo systemctl reload apache2
```

5. WSGI entrypoint:
- `wsgi.py` is provided at `/var/www/cachelens/wsgi.py`.
- It exposes `application` for Apache/mod_wsgi.

6. Cloudflare Tunnel notes:
- Keep Apache on HTTP (`:3034`) and terminate TLS at Cloudflare.
- Keep `APP_BASE_URL=https://cachelens.siliconpulse.net` so generated links remain HTTPS.

## Notes
- MVP region is single-region (`region=server-location`).
- Requests block localhost/private networks and only allow `http/https`.
- CacheLens is fully free and does not include payment/checkout flows.
