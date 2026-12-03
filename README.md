# FakeJob Detector

Application web sécurisée de détection des offres d'emploi frauduleuses (mini-projet de sécurité logicielle, sujet 12).

- **Authentification, MFA, RBAC, journal de sécurité** : fournis par [auth-kit](https://github.com/diwalkerDZ22/auth-kit) (branche `sprint-9-journal`). Second facteur : lien de confirmation par email (heure, IP, navigateur, « Ce n'est pas moi »).
- **Rôles** : `user` (analyse des offres, `jobs:classify`) ; `admin` (analyse, comptes `users:manage`, journal `security:read`).
- **Analyse** : `POST /jobs/classify` renvoie la classe prédite, la probabilité de fraude, la confiance, le niveau de risque et un avertissement. Sans modèle, le résultat est **aléatoire** (`aleatoire-v0`). Pour brancher le modèle : déposer le pipeline scikit-learn (joblib) dans `backend/models/` et renseigner `MODEL_PATH` dans `.env`. Voir **[docs/Integrer-le-modele.md](docs/Integrer-le-modele.md)**.

## Installation

auth-kit doit être cloné **à côté** de ce dépôt :

```
GitHub/
  auth-kit/                       (branche sprint-9-journal)
  FakeJobApplicationRecognition/
```

### Backend

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate      # Windows
python -m pip install -r requirements-dev.txt        # installe aussi auth-kit (../../auth-kit/backend)
cp .env.example .env                                 # AUTH_SECRET_KEY, DATABASE_URL (Supabase ou SQLite)
alembic upgrade head                                 # tables d'auth-kit
python -m fakejob.cli seed-roles                     # rôles user / admin
python -m uvicorn --factory fakejob.main:create_app --reload   # http://127.0.0.1:8000/docs
```

Premier administrateur : s'inscrire, puis `python -m fakejob.cli promote <username>`.

### Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, /api relayé vers le backend
```

## Tests

```bash
cd backend && python -m pytest
cd frontend && npm test && npm run lint && npm run build
```

Après un changement de l'API : `python -m fakejob.openapi ../frontend/openapi.json` puis `npm run gen:api` (le test `test_contrat_openapi_a_jour` le vérifie).

## Documentation

`docs/Integrer-le-modele.md` : brancher le modèle d'IA. `docs/` : sprints 1 à 4 (rôles, vérification email, format d'erreur, contrat de classification). Le kit est documenté dans `auth-kit/docs/` (dont `Sprint9-Journal-de-securite.md`).
