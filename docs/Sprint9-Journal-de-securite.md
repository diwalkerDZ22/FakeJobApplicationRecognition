# Sprint 9 : journal de sécurité

## Contexte

Les événements de sécurité (connexions, refus, changements de mot de passe, actions des administrateurs) n'étaient écrits que dans les logs de la console : rien de consultable après coup, rien pour un administrateur. Le sujet du projet FakeJob demande une interface d'administration qui permette de **consulter les journaux de sécurité**.

Objectifs :

1. Une table `security_events` remplie par le kit à chaque événement de sécurité.
2. Une route d'administration pour la consulter, filtrée et paginée, protégée par une permission dédiée.
3. Une page prête à l'emploi dans `@auth-kit/react/ui`.
4. Un point d'entrée pour que le projet ajoute ses propres événements (`kit.record_event`).

---

## Choix retenus

| Choix | Raison |
|--------|--------|
| Table en base plutôt que fichier de logs | Consultable par l'admin, filtrable, survit aux redémarrages et aux déploiements |
| Fonctionnalité optionnelle `audit` (active par défaut) | Un projet qui n'en veut pas n'écrit rien et ne monte pas la route |
| Permission séparée `security:read` (`AUDIT_PERMISSION`) | Lire le journal et gérer les comptes sont deux droits différents (auditeur sans droit de modification) |
| `audit.record()` appelé **après** le commit du service, avec son propre commit | Un échec de connexion lève une `ApiError` : l'événement doit être enregistré quand même |
| Un échec d'écriture du journal est loggé, jamais propagé | Le journal ne doit pas rendre l'application indisponible |
| Pas d'email, de mot de passe ni de token dans `details` ; le username tapé n'est pas stocké pour un compte inconnu | Le journal ne doit pas devenir une fuite de données ; un utilisateur tape parfois son mot de passe dans le champ username |
| `rate_limited` enregistré au plus une fois par minute, par IP et par route | Une attaque ne doit pas remplir la table |
| Niveaux `info` / `warning` / `critical` | L'admin repère d'abord ce qui compte (`login_denied`, `refresh_reuse`) |
| Rétention de 90 jours (`AUTH_AUDIT_RETENTION_DAYS`, `auth-kit cleanup --audit-days`) | La table ne grossit pas indéfiniment |
| RLS activé sur PostgreSQL | Même règle que les autres tables (Supabase) |

---

## Table `security_events`

| Colonne | Type | Contenu |
|---------|------|---------|
| `id` | int | |
| `created_at` | datetime UTC | indexée |
| `event` | str(64) | code de l'événement, indexé |
| `level` | str(16) | `info`, `warning` ou `critical` (contrainte CHECK) |
| `user_id` | int, FK `users` (SET NULL) | compte concerné ; NULL si inconnu |
| `actor_id` | int, FK `users` (SET NULL) | auteur quand ce n'est pas le compte (admin) |
| `ip` | str(64) | IP de la requête |
| `user_agent` | str(255) | navigateur |
| `details` | JSON | petit dictionnaire propre à l'événement |

Migration `9b1f3c7d5e21` (branche `auth_kit`).

## Événements du kit

| Événement | Niveau | Quand | `details` |
|-----------|--------|-------|-----------|
| `register` | info | inscription | |
| `register_existing_email` | info | inscription avec l'email d'un compte existant (avis envoyé au titulaire) | |
| `email_verified` | info | lien d'inscription cliqué | |
| `login_failed` | warning | mauvais mot de passe ou identifiant inconnu | `reason` : `bad_password` / `unknown_user` |
| `login_refused` | warning | bon mot de passe, compte désactivé ou non vérifié | `reason` : `disabled` / `unverified` |
| `login_blocked` | warning | trop d'échecs sur ce compte | |
| `login_link_sent` | info | mot de passe correct, lien de connexion envoyé | |
| `login_success` | info | session ouverte | `method` : `email_link` / `password` (dev) |
| `login_denied` | critical | « Ce n'est pas moi » | |
| `logout` | info | déconnexion | `session_id` |
| `refresh_reuse` | critical | refresh token déjà remplacé réutilisé : session révoquée | `session_id` |
| `password_reset_requested` | info | mot de passe oublié (compte existant) | |
| `password_reset` | info | mot de passe réinitialisé par lien | |
| `password_changed` | info | mot de passe changé depuis le profil | |
| `password_change_failed` | warning | mot de passe actuel faux | |
| `session_revoked` | info | un appareil déconnecté à distance | `session_id` |
| `sessions_revoked` | info | « déconnecter les autres appareils » | `count` |
| `user_updated` | warning | rôle ou état changé par un admin (`actor_id` = l'admin) | `role` / `disabled` : `{from, to}` |
| `permission_denied` | warning | route refusée par `require_permission` | `permission`, `path` |
| `rate_limited` | warning | limite par IP atteinte (1 fois / min / IP / route) | `limit`, `path` |

## API

`GET /admin/security-events` (permission `security:read`, fonctionnalité `audit`) :

| Paramètre | |
|-----------|---|
| `event` | code exact |
| `level` | `info`, `warning`, `critical` |
| `user_id` | compte concerné |
| `since` | date ISO 8601 |
| `limit` / `offset` | 1 à 200 (défaut 50) / 0 |

Réponse `SecurityEventList` : `items` (du plus récent au plus ancien, avec `username` et `actor_username`), `total`, `limit`, `offset`.

## Événements du projet

```python
@app.post("/jobs/classify")
def classify(request: Request, user: User = Depends(kit.current_user), db: Session = Depends(get_db)):
    ...
    kit.record_event(db, "job_classified", user=user, request=request, details={"label": result.label})
```

`level` vaut `info` par défaut. Frontend : `<AuthUIProvider messages={{ securityEvents: { job_classified: 'Offre analysée' } }}>` donne le libellé (sinon le code s'affiche).

## Frontend

- Client : `client.admin.listSecurityEvents({ event, level, user_id, since, limit, offset })`.
- Hook : `useSecurityEvents({ event, level, userId, page, pageSize })`.
- Page : `SecurityLogPage`, montée par `createAuthRoutes()` sur `paths.adminSecurity` (`/admin/security`), gardée par `AUDIT_PERMISSION`. Filtres par événement et niveau, pagination, appareil lisible (« Firefox · Windows »), détails `from → to`.
- Textes : sections `securityLog` (page) et `securityEvents` (libellés, extensibles par le projet).

## Mise à jour d'une base existante

```bash
alembic upgrade heads    # crée security_events
auth-kit seed-roles      # ou kit.seed_roles(db) : crée security:read et la donne à admin
```

Un projet qui passe ses propres `roles` doit ajouter `security:read` au rôle qui consulte le journal.

---

## Tests

`tests/test_audit.py` (15 tests) : connexion réussie, échecs (compte connu / inconnu, username non stocké), compte désactivé, « Ce n'est pas moi », inscription et vérification (pas d'email stocké), mot de passe changé / refusé, réutilisation de refresh token, déconnexion, permission refusée, modification par l'admin, filtres et pagination, rate-limit journalisé une seule fois, fonctionnalité désactivée, événements du projet, nettoyage. Frontend : page avec libellés du kit et du projet, accès refusé sans la permission.

## Critères de done

- [x] Table, migration (SQLite et PostgreSQL, `alembic check` propre)
- [x] Événements du kit enregistrés, sans données sensibles
- [x] Route filtrée et paginée, permission `security:read`
- [x] `kit.record_event()` pour le projet, `kit.cleanup_security_events()`, `auth-kit cleanup --audit-days`
- [x] Page `SecurityLogPage`, hook, client, contrat OpenAPI régénéré
- [x] 81 tests backend, 40 tests frontend, lint et build sans avertissement
