# FakeJob Detector

Application web sécurisée de détection des offres d'emploi frauduleuses par intelligence artificielle.
Mini-projet de sécurité logicielle, sujet 12 (5ᵉ année ING, Université Abderrahmane Mira de Béjaïa) : Dhia Eddine Triki, Walid Rahem.

## Lancer le projet (3 commandes)

Prérequis : **Python 3.11 ou plus récent** et **Git**. Ni Node.js, ni base de données, ni compte externe.

```bash
git clone https://github.com/diwalkerDZ22/FakeJobApplicationRecognition.git
cd FakeJobApplicationRecognition
python installer.py        # 2 à 5 minutes la première fois
python lancer.py           # ouvre http://127.0.0.1:8000
```

Sous macOS ou Linux, utiliser `python3` si `python` n'existe pas.

`installer.py` crée un environnement Python isolé (`backend/.venv`), une base SQLite locale, les rôles, et **deux comptes de démonstration** dont les mots de passe sont écrits dans `comptes_demo.txt` :

| Compte | Rôle | Accès |
|--------|------|-------|
| `admin` | administrateur | analyse des offres, gestion des comptes, journal de sécurité |
| `demo` | utilisateur | analyse des offres uniquement |

**Connexion en deux étapes (MFA)** : après le mot de passe, l'application envoie un lien de connexion par email. En local, les emails sont **affichés dans le terminal de `lancer.py`** (ligne `[email console] ... token=...`) : ouvrir ce lien dans le navigateur pour approuver la connexion. Il en va de même pour le lien de vérification d'un compte créé depuis la page d'inscription.

Documentation interactive de l'API : http://127.0.0.1:8000/api/docs

### Offres pour essayer

Le modèle a été entraîné sur des offres en anglais.

- **Frauduleuse** (≈ 98 %) — intitulé : `Data Entry Clerk - Work From Home` ; description : `Earn up to $3,000 per week working from home! No experience needed. We are hiring immediately. To start, you must pay a $50 registration fee for your training kit via Western Union. Send your full name and bank account details to our hiring manager on WhatsApp. Limited spots available, apply today!`
- **Légitime** (≈ 89 %) — intitulé : `Junior Backend Developer (Python)` ; description : `You will join our payments team to design and maintain REST APIs, write automated tests and take part in code reviews. You will work closely with product managers and senior engineers.` ; dans « Plus d'informations », présentation de l'entreprise : `Founded in 2012, we build accounting software used by more than 3,000 small businesses in Europe. Our engineering team of 40 people works from our Berlin office.` et profil recherché : `Bachelor degree in Computer Science or equivalent. Good knowledge of Python and SQL. Experience with Git. Knowledge of Django or FastAPI is a plus.`

## Contenu

| Dossier | Contenu |
|---------|---------|
| `backend/` | API FastAPI : application `fakejob` (route d'analyse `POST /jobs/classify`, rôles, intégration du modèle), tests |
| `backend/models/` | Modèle entraîné : TF-IDF + régression logistique pondérée (`model.pkl`, `vectorizer.pkl`) |
| `ml/` | Entraînement (`train_model.py`), essais (`try_model.py`), résultats (`resultats_entrainement.txt` : exactitude, précision, rappel, F1, matrice de confusion) |
| `frontend/` | Interface React (Vite) ; `frontend/dist/` est la version compilée servie par `lancer.py` |
| `auth-kit/` | Notre bibliothèque d'authentification et d'autorisation (Python + React) : MFA par lien email, sessions par appareil, RBAC, journal de sécurité, rate-limit, protections CSRF. Voir `auth-kit/README.md` et `auth-kit/docs/` |
| `docs/` | Documents de conception du projet |

## Sécurité, en bref

- **MFA** : mot de passe (bcrypt) puis lien de connexion à usage unique (15 min) indiquant l'heure, l'IP et le navigateur, avec « Ce n'est pas moi ».
- **RBAC** : rôles `user` / `admin`, une permission vérifiée par route côté serveur (`jobs:classify`, `users:manage`, `security:read`), menus et pages gardés côté interface.
- **Sessions** : access token JWT de 30 min en mémoire ; refresh token opaque en cookie `httpOnly` `SameSite=Strict`, stocké haché, renouvelé à chaque usage avec détection de réutilisation ; révocation immédiate.
- **Durcissement** : rate-limit par IP et par compte, mots de passe fuités refusés (Have I Been Pwned, k-anonymat), réponses identiques que le compte existe ou non, validation Pydantic, erreurs sans détail interne, en-têtes CSP / X-Frame-Options / Referrer-Policy, RLS sur la base Supabase de production.
- **Journal de sécurité** consultable par l'administrateur (page « Journal »).

## Pour aller plus loin

<details>
<summary>Mode développement (frontend Vite, PostgreSQL / Supabase, emails réels), tests</summary>

### Mode développement

```bash
cd backend
.venv\Scripts\activate                       # Windows ; source .venv/bin/activate sous macOS / Linux
python -m uvicorn --factory fakejob.main:create_app --reload   # API seule : http://127.0.0.1:8000/docs
```

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, /api relayé vers le backend
```

En mode Vite, les liens des emails doivent pointer vers le port 5173 : `AUTH_FRONTEND_VERIFY_URL=http://localhost:5173/verify-email` et `AUTH_FRONTEND_RESET_URL=http://localhost:5173/reset-password` dans `backend/.env`. Après une modification du frontend, `npm run build` met à jour `frontend/dist/`.

### Base PostgreSQL (Supabase) et emails réels

Dans `backend/.env` (toutes les options : `backend/.env.example`) : `DATABASE_URL` en URL du **Session pooler** Supabase (`aws-1-<région>.pooler.supabase.com`), `EMAIL_BACKEND=resend` et `RESEND_API_KEY`. Puis `alembic upgrade head` et `python -m fakejob.cli seed-roles` dans `backend/`. Premier administrateur : s'inscrire, puis `python -m fakejob.cli promote <username>`.

### Tests

```bash
cd backend && .venv/Scripts/python -m pip install -r requirements-dev.txt && .venv/Scripts/python -m pytest
cd frontend && npm test && npm run lint && npm run build
cd auth-kit/backend && python -m pytest
```

### Modèle

Réentraîner : télécharger le dataset Kaggle « Real / Fake Job Posting Prediction » dans `ml/data/fake_job_postings.csv`, puis `pip install -r ml/requirements.txt` et `python ml/train_model.py`. Voir `docs/Integrer-le-modele.md`.

</details>
