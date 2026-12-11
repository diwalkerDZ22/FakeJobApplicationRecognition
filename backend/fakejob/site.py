"""Déploiement : un seul service pour l'API et le frontend.

    /api/*   l'application FastAPI (create_app), comme le proxy Vite en développement
    /*       le frontend compilé (frontend/dist), avec repli sur index.html pour les routes React

Une seule origine : le cookie du refresh token (SameSite=Strict) et la protection CSRF
fonctionnent sans CORS. Les en-têtes de sécurité (CSP, HSTS...) s'appliquent à tout le site.

    uvicorn --factory fakejob.site:create_site --proxy-headers --forwarded-allow-ips="*"
"""
import base64
import hashlib
import os
import re
from pathlib import Path

from fastapi import FastAPI
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.staticfiles import StaticFiles

from fakejob.main import create_app

DEFAULT_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


class SPAStaticFiles(StaticFiles):
    """Fichiers du frontend ; un chemin inconnu (ex. /analyse) renvoie index.html, le routeur React fait le reste."""

    async def get_response(self, path, scope):
        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404:
                raise
            response = None
        is_asset = path.replace("\\", "/").startswith("assets/")
        if response is None or response.status_code == 404:
            if is_asset:   # ancien fichier d'une version précédente : vraie 404, pas index.html
                raise StarletteHTTPException(404)
            response = await super().get_response("index.html", scope)
        if is_asset:
            # Noms de fichiers avec empreinte (Vite) : cache long sans risque
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            # index.html et fichiers sans empreinte : toujours revalidés (nouvelle version visible tout de suite)
            response.headers["Cache-Control"] = "no-cache"
        return response


def _inline_script_hashes(index_html: str) -> list[str]:
    """Empreintes CSP des scripts inline d'index.html (script anti-flash du thème)."""
    hashes = []
    for body in re.findall(r"<script>(.*?)</script>", index_html, flags=re.S):
        digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode()
        hashes.append(f"'sha256-{digest}'")
    return hashes


def security_headers(index_html: str, hsts: bool) -> dict[str, str]:
    csp = "; ".join([
        "default-src 'self'",
        "script-src 'self' " + " ".join(_inline_script_hashes(index_html)),
        "style-src 'self' 'unsafe-inline'",   # attributs style des composants React
        "img-src 'self' data:",
        "connect-src 'self'",
        "font-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ])
    headers = {
        "Content-Security-Policy": csp,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",   # les liens des mails contiennent un token
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cross-Origin-Opener-Policy": "same-origin",
    }
    if hsts:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return headers


def create_site(env_file: str | None = ".env", dist: str | os.PathLike | None = None, **app_kwargs) -> FastAPI:
    dist_dir = Path(dist or os.environ.get("FRONTEND_DIST") or DEFAULT_DIST)
    index = dist_dir / "index.html"
    if not index.is_file():
        raise RuntimeError(f"Frontend compilé introuvable : {index} (cd frontend && npm run build)")

    api = create_app(env_file, **app_kwargs)
    kit = api.state.auth_kit
    headers = security_headers(index.read_text(encoding="utf-8"), hsts=kit.ctx.settings.cookie_secure)

    site = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    docs_paths = ("/api/docs", "/api/redoc")

    @site.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)
        for name, value in headers.items():
            # Swagger (API_DOCS=true, en local) charge ses scripts depuis un CDN : pas de CSP sur ses pages
            if name == "Content-Security-Policy" and request.url.path.startswith(docs_paths):
                continue
            response.headers.setdefault(name, value)
        return response

    site.mount("/api", api)
    site.mount("/", SPAStaticFiles(directory=dist_dir, html=True), name="frontend")
    site.state.api = api
    return site
