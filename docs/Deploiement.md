# Déploiement (Render + Supabase + Resend)

Branche `deploiement`. Un seul service web sert l'API (`/api/*`) et le frontend compilé (`/*`) :

- une seule origine : le cookie du refresh token (`SameSite=Strict`, `Secure`, `httpOnly`) et l'en-tête CSRF fonctionnent sans CORS ;
- en-têtes de sécurité sur tout le site (`backend/fakejob/site.py`) : CSP stricte (aucun script inline sauf le script du thème, autorisé par empreinte SHA-256), HSTS, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` (les liens des mails contiennent un token), `nosniff` ;
- Swagger et le schéma OpenAPI désactivés en production (`API_DOCS=false`) ;
- le conteneur tourne sous un utilisateur non root ; migrations et rôles appliqués à chaque démarrage (idempotents).

## Image Docker

```bash
docker build -t fakejob --build-context authkit=../auth-kit .   # avec le dossier auth-kit local
docker build -t fakejob --build-arg GITHUB_TOKEN=<jeton> .      # auth-kit cloné depuis GitHub (tag v0.9.0)
docker run -p 8000:8000 --env-file backend/.env -e AUTH_COOKIE_SECURE=false fakejob   # test local en HTTP
```

## Render

1. **auth-kit privé** : soit le rendre public (aucun secret dans son historique ; `docs/Journal.md` cite des usernames et une adresse email à retirer avant), soit créer un jeton GitHub *fine-grained* en lecture seule sur le dépôt auth-kit (Contents: Read) et le donner dans `GITHUB_TOKEN`.
2. Render → **New → Blueprint** → dépôt FakeJobApplicationRecognition : `render.yaml` crée le service `fakejob` (Docker, offre gratuite, Francfort, branche `deploiement`).
3. Renseigner les variables demandées :

| Variable | Valeur |
|----------|--------|
| `DATABASE_URL` | Supabase, **Session pooler** : `postgresql://postgres.<ref>:<mdp>@aws-1-eu-central-1.pooler.supabase.com:5432/postgres` |
| `AUTH_SECRET_KEY` | générée par Render |
| `RESEND_API_KEY` | clé Resend |
| `MAIL_FROM` | `no-reply@<domaine vérifié>` (avec `onboarding@resend.dev`, seule l'adresse du compte Resend reçoit les mails) |
| `AUTH_FRONTEND_VERIFY_URL` | `https://<service>.onrender.com/verify-email` |
| `AUTH_FRONTEND_RESET_URL` | `https://<service>.onrender.com/reset-password` |
| `GITHUB_TOKEN` | jeton de l'étape 1 (vide si auth-kit est public) |

4. Premier déploiement, puis le premier admin : s'inscrire sur le site, puis dans Render → **Shell** : `python -m fakejob.cli promote <username>` (ou depuis un poste local branché sur la même base).

Offre gratuite : le service s'endort après une quinzaine de minutes sans visite, le réveil prend 30 à 60 s. **Ouvrir le site quelques minutes avant la démonstration.**

## Domaine (facultatif)

Domaine gratuit un an avec le GitHub Student Developer Pack (`.me`, `.tech`...), ou quelques euros.

- **Resend** : Domains → Add domain, ajouter les enregistrements DNS (MX, SPF, DKIM), puis `MAIL_FROM=no-reply@<domaine>` : les mails partent vers toutes les adresses.
- **Render** : Settings → Custom Domains (`fakejob.<domaine>`), puis mettre à jour `AUTH_FRONTEND_VERIFY_URL` et `AUTH_FRONTEND_RESET_URL`.

## Limites connues

- Rate-limit en mémoire : valable avec une seule instance (le cas de l'offre gratuite). Plusieurs instances : `RATE_LIMIT_STORAGE_URI=redis://...`.
- Le jeton GitHub passe en argument de build de l'étape de clonage uniquement : il n'est pas dans l'image finale. Le plus simple reste un auth-kit public.
