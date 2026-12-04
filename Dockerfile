# syntax=docker/dockerfile:1
# Image de production : API FastAPI + frontend React compilé, servis par un seul processus.
#   docker build -t fakejob .                                        # auth-kit cloné depuis GitHub
#   docker build -t fakejob --build-context authkit=../auth-kit .     # auth-kit local (sans jeton)
#   docker run -p 8000:8000 --env-file backend/.env -e AUTH_COOKIE_SECURE=false fakejob
# Arborescence reproduite dans l'image (chemins relatifs inchangés) :
#   /src/auth-kit/          bibliothèque auth-kit (version AUTH_KIT_REF)
#   /src/app/backend/       FakeJob
#   /src/app/frontend/dist  frontend compilé

ARG AUTH_KIT_REF=v0.9.0

# --- 1. auth-kit ------------------------------------------------------------------------------
FROM node:24-bookworm AS authkit-git
ARG AUTH_KIT_REF
ARG AUTH_KIT_REPO=github.com/diwalkerDZ22/auth-kit.git
# Dépôt auth-kit privé : jeton GitHub en lecture seule (variable GITHUB_TOKEN de l'hébergeur).
# Il ne sert qu'à cette étape et n'est pas copié dans l'image finale.
ARG GITHUB_TOKEN=""
RUN if [ -n "$GITHUB_TOKEN" ]; then url="https://x-access-token:${GITHUB_TOKEN}@${AUTH_KIT_REPO}"; else url="https://${AUTH_KIT_REPO}"; fi \
 && git clone --quiet --depth 1 --branch "$AUTH_KIT_REF" "$url" /auth-kit \
 && rm -rf /auth-kit/.git

# Étape remplaçable par --build-context authkit=<dossier auth-kit>
FROM scratch AS authkit
COPY --from=authkit-git /auth-kit/ /

# --- 2. Frontend --------------------------------------------------------------------------------
FROM node:24-bookworm AS frontend
COPY --from=authkit /frontend/packages/auth-kit/package.json /src/auth-kit/frontend/packages/auth-kit/package.json
COPY --from=authkit /frontend/packages/auth-kit/src /src/auth-kit/frontend/packages/auth-kit/src
WORKDIR /src/app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# --- 3. Image finale ----------------------------------------------------------------------------
FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

COPY --from=authkit /backend/pyproject.toml /backend/README.md /src/auth-kit/backend/
COPY --from=authkit /backend/src /src/auth-kit/backend/src
WORKDIR /src/app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/ ./
COPY --from=frontend /src/app/frontend/dist /src/app/frontend/dist

RUN useradd --create-home --uid 10001 app
USER app

# Réglages de production (les secrets viennent de l'hébergeur : voir docs/Deploiement.md)
ENV PORT=8000 \
    FRONTEND_DIST=/src/app/frontend/dist \
    API_DOCS=false \
    EMAIL_BACKEND=resend \
    AUTH_COOKIE_SECURE=true \
    AUTH_LOGIN_EMAIL_REQUIRED=true \
    AUTH_APP_NAME="FakeJob Detector" \
    MODEL_PATH=models/model.pkl \
    VECTORIZER_PATH=models/vectorizer.pkl \
    MODEL_VERSION=tfidf-logreg-v1
EXPOSE 8000

# Migrations et rôles à chaque démarrage (idempotents), puis le serveur derrière le proxy de l'hébergeur
CMD ["sh", "-c", "python -m alembic upgrade head && python -m fakejob.cli seed-roles && exec python -m uvicorn --factory fakejob.site:create_site --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
