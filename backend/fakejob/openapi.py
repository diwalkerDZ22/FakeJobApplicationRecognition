"""Écrit le contrat OpenAPI de l'application (source des types du frontend).

    cd backend
    python -m fakejob.openapi ../frontend/openapi.json
    cd ../frontend && npm run gen:api
"""
import json
import sys


def build_openapi() -> dict:
    # Réglages fixes : le contrat ne dépend ni du .env ni de la machine
    from auth_kit import AuthSettings

    from fakejob.config import AppSettings
    from fakejob.main import create_app

    app = create_app(
        env_file=None,
        app_settings=AppSettings(_env_file=None, DATABASE_URL="sqlite://", EMAIL_BACKEND="console"),
        auth_settings=AuthSettings(_env_file=None, secret_key="openapi-only-0123456789abcdef0123456789"),
    )
    return app.openapi()


def dump(schema: dict) -> str:
    return json.dumps(schema, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


if __name__ == "__main__":
    output = dump(build_openapi())
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
            f.write(output)
    else:
        sys.stdout.write(output)
