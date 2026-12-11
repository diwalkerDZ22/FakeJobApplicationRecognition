"""Installation de FakeJob Detector en local (Windows, macOS, Linux).

    python installer.py

Crée backend/.venv, installe les dépendances, écrit backend/.env (base SQLite locale, liens de
connexion affichés dans le terminal : aucun compte externe nécessaire), crée la base, les rôles
et deux comptes de démonstration (comptes_demo.txt). Relançable sans risque.
"""
import os
import secrets
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
VENV = BACKEND / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
ENV_FILE = BACKEND / ".env"
ACCOUNTS_FILE = ROOT / "comptes_demo.txt"
URL = "http://127.0.0.1:8000"

DEMO_ACCOUNTS = [("admin", "admin@fakejob.local", "admin"), ("demo", "demo@fakejob.local", "user")]


def step(message: str) -> None:
    print(f"\n==> {message}", flush=True)


def run(*args: str, capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(PYTHON), *args], cwd=BACKEND, check=not capture,
        capture_output=capture, text=True, encoding="utf-8", errors="replace",
    )


def write_env() -> None:
    ENV_FILE.write_text(
        "\n".join([
            "# Configuration locale générée par installer.py (voir .env.example pour toutes les options)",
            "DATABASE_URL=sqlite:///./fakejob.db",
            "LOG_LEVEL=INFO",
            "API_DOCS=true",
            "# Les mails (liens de vérification et de connexion) sont écrits dans le terminal de lancer.py",
            "EMAIL_BACKEND=console",
            "PASSWORD_BREACH_CHECK=true",
            "RATE_LIMIT_STORAGE_URI=memory://",
            "MODEL_PATH=models/model.pkl",
            "VECTORIZER_PATH=models/vectorizer.pkl",
            "MODEL_VERSION=tfidf-logreg-v1",
            f"AUTH_SECRET_KEY={secrets.token_hex(32)}",
            "AUTH_APP_NAME=FakeJob Detector",
            f"AUTH_FRONTEND_VERIFY_URL={URL}/verify-email",
            f"AUTH_FRONTEND_RESET_URL={URL}/reset-password",
            "AUTH_LOGIN_EMAIL_REQUIRED=true",
            "AUTH_COOKIE_SECURE=false",
            "",
        ]),
        encoding="utf-8",
    )


def create_demo_accounts() -> None:
    lines = [
        "Comptes de démonstration de FakeJob Detector (base locale)",
        f"Application : {URL}",
        "Après le mot de passe, le lien de connexion s'affiche dans le terminal de lancer.py",
        "(ligne « [email console] ... token=... ») : l'ouvrir dans le navigateur.",
        "",
    ]
    for username, email, role in DEMO_ACCOUNTS:
        result = run("-m", "fakejob.cli", "create-user", username, email, "--role", role, capture=True)
        output = (result.stdout or "") + (result.stderr or "")
        if result.returncode != 0 or "Mot de passe : " not in output:
            print(f"  {username} : non créé ({output.strip().splitlines()[-1] if output.strip() else 'erreur'})")
            continue
        password = output.split("Mot de passe : ", 1)[1].split()[0]
        lines.append(f"{username:<6} (rôle {role:<5}) mot de passe : {password}")
    ACCOUNTS_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(ACCOUNTS_FILE.read_text(encoding="utf-8"))


def main() -> int:
    if sys.version_info < (3, 11):
        print(f"Python 3.11 ou plus récent est nécessaire (version actuelle : {sys.version.split()[0]}).")
        return 1
    if not (ROOT / "frontend" / "dist" / "index.html").is_file():
        print("frontend/dist/index.html manquant : cd frontend && npm install && npm run build")
        return 1

    step("Environnement Python (backend/.venv)")
    if not PYTHON.exists():
        venv.create(VENV, with_pip=True)
    run("-m", "pip", "install", "--disable-pip-version-check", "-q", "--upgrade", "pip")

    step("Dépendances : FastAPI, auth-kit, scikit-learn... (quelques minutes la première fois)")
    run("-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", "requirements.txt")

    step("Configuration (backend/.env)")
    fresh = not ENV_FILE.exists()
    if fresh:
        write_env()
        print("  créée : base SQLite locale, mails affichés dans le terminal")
    else:
        print("  backend/.env existe déjà : conservé")

    step("Base de données")
    run("-m", "alembic", "upgrade", "head")

    step("Rôles et permissions (user, admin)")
    run("-m", "fakejob.cli", "seed-roles")

    step("Comptes de démonstration")
    if ACCOUNTS_FILE.exists():
        print(ACCOUNTS_FILE.read_text(encoding="utf-8"))
    elif fresh:
        create_demo_accounts()
    else:
        print("  .env existant (votre propre base) : aucun compte créé.")
        print("  Pour en créer un : cd backend puis python -m fakejob.cli create-user <nom> <email> [--role admin]")

    print("\nInstallation terminée. Lancer l'application : python lancer.py")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        print(f"\nÉchec de l'étape précédente (code {exc.returncode}). Corrigez le problème affiché puis relancez : python installer.py")
        sys.exit(1)
