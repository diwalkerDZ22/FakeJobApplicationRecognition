"""Rôles et permissions de l'application (RBAC), synchronisés en base par kit.seed_roles(db)."""
from auth_kit import ADMIN_PERMISSION, AUDIT_PERMISSION, RoleSpec

CLASSIFY_PERMISSION = "jobs:classify"

PERMISSIONS: dict[str, str] = {
    CLASSIFY_PERMISSION: "Soumettre une offre d'emploi à l'analyse",
    ADMIN_PERMISSION: "Gérer les comptes et leurs rôles",
    AUDIT_PERMISSION: "Consulter le journal de sécurité",
}

ROLES: dict[str, RoleSpec] = {
    "user": RoleSpec("Utilisateur : analyse des offres", (CLASSIFY_PERMISSION,)),
    "admin": RoleSpec("Administrateur : comptes et journal de sécurité", (CLASSIFY_PERMISSION, ADMIN_PERMISSION, AUDIT_PERMISSION)),
}
