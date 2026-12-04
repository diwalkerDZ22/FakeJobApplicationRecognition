"""Commandes de l'application (rôles du projet, nettoyage).

    python -m fakejob.cli seed-roles              # rôles user / admin et leurs permissions
    python -m fakejob.cli promote <username>      # donne le rôle admin (premier administrateur)
    python -m fakejob.cli create-user <username> <email> [--role user]   # compte vérifié, mot de passe généré
    python -m fakejob.cli cleanup                 # liens, sessions et journal périmés (à planifier)

Base : DATABASE_URL (variable ou .env du dossier courant).
"""
import argparse
import secrets
import sys

from sqlalchemy.orm import sessionmaker

from auth_kit import AuthSettings
from auth_kit.adapters import ConsoleEmailSender, NoRateLimiter
from auth_kit.db import create_engine_from_url
from auth_kit.models import Role, User
from auth_kit.services.accounts import create_user, get_user_by_email, get_user_by_username

from fakejob.config import AppSettings
from fakejob.main import build_kit


def _context(env_file: str):
    app_settings = AppSettings(_env_file=env_file)
    auth_settings = AuthSettings(_env_file=env_file)
    engine = create_engine_from_url(app_settings.DATABASE_URL, sslmode=app_settings.DATABASE_SSLMODE)
    db = sessionmaker(bind=engine)()
    # Aucune route servie ici : get_db, mails et rate-limit ne sont pas utilisés
    kit = build_kit(app_settings, auth_settings, get_db=lambda: db, email=ConsoleEmailSender(), rate_limiter=NoRateLimiter())
    return kit, db


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m fakejob.cli")
    parser.add_argument("--env-file", default=".env")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-roles", help="crée / synchronise les rôles et permissions")
    promote = commands.add_parser("promote", help="donne le rôle admin à un compte")
    promote.add_argument("username")
    create = commands.add_parser("create-user", help="crée un compte vérifié (démo), mot de passe généré")
    create.add_argument("username")
    create.add_argument("email")
    create.add_argument("--role", default="user")
    commands.add_parser("cleanup", help="supprime les liens, sessions et événements périmés")
    args = parser.parse_args(argv)

    kit, db = _context(args.env_file)
    try:
        if args.command == "seed-roles":
            kit.seed_roles(db)
            for name, spec in kit.ctx.roles.items():
                print(f"  {name}: {', '.join(spec.permissions) or '(aucune permission)'}")
        elif args.command == "promote":
            user = db.query(User).filter(User.username == args.username).first()
            if user is None:
                print(f"Compte {args.username!r} introuvable.", file=sys.stderr)
                return 1
            user.role_id = db.query(Role).filter(Role.name == "admin").one().id
            user.token_version = (user.token_version or 0) + 1   # nouveaux droits à la prochaine connexion
            db.commit()
            print(f"{user.username} est maintenant administrateur (reconnexion nécessaire).")
        elif args.command == "create-user":
            if get_user_by_username(db, args.username) or get_user_by_email(db, args.email):
                print("Username ou email déjà utilisé.", file=sys.stderr)
                return 1
            if args.role not in kit.ctx.roles:
                print(f"Rôle inconnu : {args.role} (disponibles : {', '.join(kit.ctx.roles)})", file=sys.stderr)
                return 1
            password = secrets.token_urlsafe(12)
            create_user(db, username=args.username, email=args.email, password=password, role=args.role, verified=True)
            print(f"Compte {args.username} ({args.role}) créé. Mot de passe : {password}")
        elif args.command == "cleanup":
            links, sessions = kit.cleanup(db)
            events = kit.cleanup_security_events(db)
            print(f"{links} lien(s), {sessions} session(s) et {events} événement(s) supprimés.")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
