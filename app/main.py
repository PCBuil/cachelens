import hmac
import secrets
from datetime import date

from flask import Flask, Response, current_app, redirect, render_template, request, url_for

from .config import Config
from .db import init_app as init_db_app
from .inspector import inspect_url
from .models import ensure_token, last_logs, log_inspection

TOKEN_COOKIE = "cachelens_token"


def _client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return forwarded or request.remote_addr or "0.0.0.0"


def _get_or_create_token():
    token = request.cookies.get(TOKEN_COOKIE)
    created = False
    if not token:
        token = secrets.token_urlsafe(24)
        created = True
    ensure_token(token)
    return token, created


def _attach_token_cookie(resp: Response, token: str):
    resp.set_cookie(TOKEN_COOKIE, token, max_age=60 * 60 * 24 * 365, secure=False, httponly=False, samesite="Lax")
    return resp


def _authorized_admin() -> bool:
    expected = current_app.config["ADMIN_PASSWORD"]
    from_query = request.args.get("password")
    if from_query and hmac.compare_digest(from_query, expected):
        return True

    auth = request.authorization
    if auth and auth.password and hmac.compare_digest(auth.password, expected):
        return True
    return False


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    init_db_app(app)

    @app.get("/")
    def index():
        token, created = _get_or_create_token()
        resp = render_template("index.html", token=token)
        response = Response(resp)
        if created:
            _attach_token_cookie(response, token)
        return response

    @app.get("/favicon.ico")
    def favicon():
        return redirect(url_for("static", filename="favicon.svg"), code=302)

    @app.post("/inspect")
    def inspect():
        token, created = _get_or_create_token()
        ip = _client_ip()
        url = (request.form.get("url") or "").strip()

        try:
            report = inspect_url(url)
        except Exception as exc:
            log_inspection(token, ip, url, None, None, None, None, str(exc))
            resp = render_template("result.html", result={"error": str(exc), "input_url": url, "headers": {}}, remaining=None, is_paid=True)
            response = Response(resp)
            if created:
                _attach_token_cookie(response, token)
            return response, 400

        log_inspection(
            token,
            ip,
            report.get("input_url") or url,
            report.get("status_code"),
            report.get("cf_cache_status"),
            report.get("cf_ray"),
            report.get("age"),
            report.get("error") or "ok",
        )

        resp = render_template("result.html", result=report, remaining=None, is_paid=True)
        response = Response(resp)
        if created:
            _attach_token_cookie(response, token)
        return response

    @app.get("/about")
    def about():
        token, created = _get_or_create_token()
        resp = render_template("about.html", token=token)
        response = Response(resp)
        if created:
            _attach_token_cookie(response, token)
        return response

    @app.get("/admin")
    def admin():
        if not _authorized_admin():
            return Response("Unauthorized", 401, {"WWW-Authenticate": 'Basic realm="CacheLens Admin"'})
        logs = last_logs(200)
        return render_template("admin.html", logs=logs)

    @app.get("/sitemap.xml")
    def sitemap():
        base_url = current_app.config.get("APP_BASE_URL", "").rstrip("/")
        if not base_url:
            base_url = request.url_root.rstrip("/")
        today = date.today().isoformat()
        urls = [
            ("/", "daily", "1.0"),
            ("/about", "weekly", "0.8"),
        ]
        xml = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        ]
        for path, changefreq, priority in urls:
            xml.append("<url>")
            xml.append(f"<loc>{base_url}{path}</loc>")
            xml.append(f"<lastmod>{today}</lastmod>")
            xml.append(f"<changefreq>{changefreq}</changefreq>")
            xml.append(f"<priority>{priority}</priority>")
            xml.append("</url>")
        xml.append("</urlset>")
        return Response("\n".join(xml), mimetype="application/xml")

    @app.get("/robots.txt")
    def robots():
        base_url = current_app.config.get("APP_BASE_URL", "").rstrip("/")
        if not base_url:
            base_url = request.url_root.rstrip("/")
        body = "\n".join(
            [
                "User-agent: *",
                "Allow: /",
                "Disallow: /admin",
                f"Sitemap: {base_url}/sitemap.xml",
            ]
        )
        return Response(body, mimetype="text/plain")

    return app


app = create_app()
