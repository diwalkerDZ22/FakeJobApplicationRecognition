# Sprint2: Verification mail

## Contexte

Le service d’authentification (`auth_app` : FastAPI + JWT + SQLAlchemy + Alembic) crée un compte à l’inscription et délivre des tokens au login **sans confirmer que l’email appartient à l’utilisateur**.

Objectif de ce sprint :

1. **Register** : créer le compte, envoyer un mail via **Resend**, compte **non utilisable** tant que l’email n’est pas confirmé.
2. **Login / refresh** : refuser la connexion si l’email n’est pas vérifié.
3. Endpoints **verify** et **resend-verification**.

---

## Choix retenus (meilleure alternative)

| Choix | Raison |
|--------|--------|
| Table `email_verifications` | Resend, rotation, expiration, audit, sans polluer `users` |
| Token `secrets.token_urlsafe(32)` | Impossible à deviner, adapté à un lien (mieux qu’un OTP 6 chiffres) |
| Hash SHA-256 en DB | Une fuite de DB ne donne pas de liens valides |
| 1 seul token actif par user | Chaque resend invalide l’ancien mail |
| **Resend** (API HTTP, pas SMTP) | Simple, délivrabilité, logs, pas de SMTP à gérer |
| Pas de JWT tant que non vérifié | Login / refresh bloqués |

À **ne pas** faire : champ `verification_token` en clair sur `User`, SMTP Gmail, code OTP bruteforçable, JWT dans le mail.

---

## État actuel (rappel)

| Élément | Détail |
|--------|--------|
| Register | `POST /auth/register` — crée le user, pas de mail, pas de `is_verified` |
| Login | `POST /auth/token` — JWT dès que username/password OK |
| Refresh | `POST /auth/refresh` — pas de check email |
| User | `id`, `username`, `email`, `full_name`, `hashed_password`, `disabled`, `refresh_token`, `role_id` |
| Mail | Aucun (pas de Resend, pas de SMTP) |

Fichiers clés :

- `auth_app/app/api/auth.py` — routes + dépendances
- `auth_app/app/db/models.py` — modèle `User`
- `auth_app/app/crud/user.py` — `create_user` / `authenticate_user`
- `auth_app/app/schemas/user.py` — `UserCreate` / `UserOut`
- `auth_app/app/core/config.py` — settings / `.env`
- `auth_app/app/core/security.py` — hash / JWT
- `auth_app/requirements.txt`

---

## Flux cible

```text
POST /register
  → User(is_verified=False)
  → token hashé en DB
  → Resend envoie le lien

POST /auth/resend-verification
  → invalide l’ancien token
  → nouveau mail Resend

POST /auth/verify { token }
  → is_verified=True

POST /auth/token
  → JWT seulement si is_verified
```

---

## Étapes de mise en œuvre

### 1. Compte Resend

1. Créer un compte sur [resend.com](https://resend.com)
2. En **dev** : domaine `onboarding@resend.dev` (envoi seulement vers **ton** email Resend)
3. En **prod** : vérifier le domaine (DNS SPF/DKIM), puis `noreply@ton-domaine.com`
4. Créer une API key → `RESEND_API_KEY` (jamais commitée)

---

### 2. Dépendances et config

Ajouter `resend` (et `slowapi` pour le rate-limit) dans `auth_app/requirements.txt`.

`.env` / `config.py` :

```env
RESEND_API_KEY=re_xxxx
MAIL_FROM=onboarding@resend.dev
MAIL_FROM_NAME=FakeJob Auth
FRONTEND_VERIFY_URL=http://localhost:3000/verify-email
VERIFICATION_TOKEN_EXPIRE_HOURS=24
```

Sans frontend, `FRONTEND_VERIFY_URL` peut pointer vers l’API : `http://127.0.0.1:8000/auth/verify`.

---

### 3. Modèle DB

Sur `User` : `is_verified = Column(Boolean, default=False, nullable=False)`.

Nouvelle table :

```text
email_verifications
  id
  user_id          FK users ON DELETE CASCADE
  token_hash       unique  (sha256 du token envoyé)
  expires_at
  used_at          nullable
  created_at
```

Migration Alembic : colonne + table. Users déjà en base : `is_verified=True` (ne pas les bloquer).

Exposer `is_verified` dans `UserOut`.

---

### 4. Module d’envoi Resend

Nouveau fichier `auth_app/app/core/email.py` :

```python
import resend
from app.core.config import settings

resend.api_key = settings.RESEND_API_KEY

def send_verification_email(to: str, verify_url: str) -> None:
    resend.Emails.send({
        "from": f"{settings.MAIL_FROM_NAME} <{settings.MAIL_FROM}>",
        "to": [to],
        "subject": "Confirmez votre adresse email",
        "html": f"""
          <p>Cliquez pour activer votre compte :</p>
          <p><a href="{verify_url}">{verify_url}</a></p>
          <p>Ce lien expire dans {settings.VERIFICATION_TOKEN_EXPIRE_HOURS} h.</p>
        """,
    })
```

Si Resend est down au register : créer le user quand même, logger l’erreur, l’utilisateur passe par `/resend-verification`.

Contenu du mail : objet clair, lien cliquable, mention d’expiration, **jamais** le mot de passe.

---

### 5. Tokens de vérification

Nouveau helper `auth_app/app/core/verification.py` :

1. `raw = secrets.token_urlsafe(32)`
2. `token_hash = hashlib.sha256(raw.encode()).hexdigest()`
3. Invalider les tokens **non utilisés** de cet user
4. Insérer une ligne `expires_at = now + VERIFICATION_TOKEN_EXPIRE_HOURS`
5. Lien : `{FRONTEND_VERIFY_URL}?token={raw}`
6. Envoyer le **raw** par mail, jamais le hash, jamais dans le JSON API

Vérification :

1. Hasher le token reçu
2. Chercher `token_hash` + `used_at is None` + `expires_at > now`
3. Marquer `used_at`, `user.is_verified = True`

---

### 6. Modifier le register

1. Vérifier username / email uniques (déjà fait)
2. `create_user` avec `is_verified=False`
3. Générer + sauver le token (hash)
4. Envoyer le mail Resend
5. Répondre **201** avec `UserOut` — **pas de JWT**, pas de login auto

---

### 7. Nouvelles routes

| Méthode | Path | Auth | Comportement |
|---------|------|------|----------------|
| POST | `/auth/register` | public | Compte + mail, pas de JWT |
| POST | `/auth/verify` | public | Body `{ "token" }` → valide ou 400 |
| POST | `/auth/resend-verification` | public | Body `{ "email" }` — **toujours 200** générique |
| POST | `/auth/token` | public | Si non vérifié → **403** `Email not verified` |
| POST | `/auth/refresh` | refresh | Même check `is_verified` |

Resend-verification :

- Si user existe et `is_verified=False` → invalider l’ancien token, nouveau token, nouveau mail
- Si email inconnu ou déjà vérifié → même message 200 : *« Si un compte existe, un email a été envoyé. »* (anti-énumération)

---

### 8. Bloquer login et refresh

Après `authenticate_user` réussi :

```text
si not user.is_verified → 403 Email not verified
sinon → access + refresh comme aujourd’hui
```

Même check sur `/auth/refresh`.

Optionnel : `get_current_active_user` refuse aussi `not is_verified` (`/me`, `/logout`, routes métier).

---

### 9. Rate-limit

Avec Resend, limiter le spam :

- register / resend : ~3 / email / 15 min
- verify : ~10 / IP / 15 min

Librairie : `slowapi`.

---

### 10. Sécurité

| Point | Pourquoi |
|--------|----------|
| Token long + aléatoire | Évite le brute-force |
| Expiration courte (24h) | Limite la fenêtre d’attaque |
| Hash en DB | Fuite DB ≠ tokens utilisables |
| Rate-limit | Anti-spam et anti-bruteforce |
| Réponses génériques sur resend | Pas d’énumération d’emails |
| Pas de JWT avant vérif | Login impossible tant que non confirmé |
| Un resend invalide l’ancien lien | Un seul token actif |

---

## Ordre de mise en œuvre

1. `resend` + variables d’env (`RESEND_API_KEY`, `MAIL_FROM`, …)
2. Migration Alembic : `is_verified` + table `email_verifications`
3. `email.py` (Resend) + `verification.py` (token hash)
4. Adapter `create_user` / `register`
5. Routes `/auth/verify` et `/auth/resend-verification`
6. Blocage login + refresh si `not is_verified`
7. Rate-limit (`slowapi`)
8. Tests

---

## Tests

- Register → 201, user `is_verified=False`, **pas** de JWT
- Login avant verify → **403**
- Verify token valide → `is_verified=True`
- Login après verify → **200** + token pair
- Token invalide / expiré / déjà utilisé → **400**
- Resend invalide l’ancien token
- Email inconnu sur resend → **200** générique (même message)
- Refresh d’un user non vérifié → **403**

---

## Critères de done

- [ ] `is_verified` sur `User` + table `email_verifications`
- [ ] Migration Alembic (users existants marqués vérifiés)
- [ ] Envoi via Resend (`core/email.py`)
- [ ] Token hashé, usage unique, expiration, rotation au resend
- [ ] Register n’émet pas de JWT
- [ ] `POST /auth/verify` et `POST /auth/resend-verification`
- [ ] Login et refresh refusent les comptes non vérifiés (403)
- [ ] `UserOut` expose `is_verified`
- [ ] Rate-limit register / resend / verify
- [ ] Tests 403 / 200 / token invalidé au resend
