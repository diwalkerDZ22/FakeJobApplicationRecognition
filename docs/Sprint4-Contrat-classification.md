# Sprint4: Contrat de la classification

## Contexte

`POST /jobs/classify` est protégée par `require_permission("jobs:classify")` mais reste un bouchon : elle ne lit aucune donnée et renvoie `{"result": "placeholder"}`.

Le modèle de détection des fausses offres **ne sera pas prêt** avant le frontend. Pour ne pas bloquer le frontend, on fige dès maintenant le **contrat** de la route (entrée, sortie, erreurs) et on le sert avec une implémentation provisoire.

Objectif de ce sprint :

1. Schémas d’entrée et de sortie définitifs pour `/jobs/classify`.
2. Une couche `classifier` isolée : le jour où le modèle arrive, **seul ce module change**.
3. Une implémentation provisoire déterministe (heuristique), clairement identifiée comme telle.

---

## Choix retenus

| Choix | Raison |
|--------|--------|
| Champs calqués sur le jeu EMSCAD (« Real or Fake Job Posting ») | Jeu de référence pour ce problème ; le modèle sera probablement entraîné dessus |
| Seuls `title` et `description` obligatoires | Une offre copiée d’un site n’a pas toujours les autres champs |
| `score` = probabilité que l’offre soit frauduleuse (0 à 1) | Même sens quel que soit le modèle |
| `risk_level` dérivé du score par des seuils fixes | Le frontend affiche un niveau sans connaître les seuils |
| `reasons` : liste de phrases en français | Expliquer le résultat à l’utilisateur ; le vrai modèle pourra la remplir (mots importants, SHAP…) ou la laisser vide |
| `model_version` dans chaque réponse | Savoir quel modèle a produit le résultat ; `heuristique-v0` tant que le modèle n’est pas branché |
| Heuristique déterministe plutôt qu’aléatoire | Même offre → même résultat : le frontend et les démos restent reproductibles |
| Pas d’historique en base | Hors périmètre ; à ajouter dans un sprint dédié |

---

## Entrée : `JobOfferIn`

| Champ | Type | Obligatoire | Contraintes |
|-------|------|-------------|-------------|
| `title` | str | oui | 1 à 200 caractères |
| `description` | str | oui | 20 à 20 000 caractères |
| `company_name` | str | non | ≤ 200 |
| `company_profile` | str | non | ≤ 10 000 |
| `requirements` | str | non | ≤ 10 000 |
| `benefits` | str | non | ≤ 10 000 |
| `location` | str | non | ≤ 200 |
| `salary_range` | str | non | ≤ 100, texte libre (`"2000-2500 €/mois"`) |
| `employment_type` | str | non | ≤ 50 (`CDI`, `Full-time`…) |
| `contact_email` | email | non | email valide |
| `url` | URL | non | http(s) |
| `telecommuting` | bool | non | |
| `has_company_logo` | bool | non | |

Les chaînes sont nettoyées (espaces en début et fin) ; une chaîne vide est traitée comme absente.

## Sortie : `ClassificationOut`

```json
{
  "label": "fraudulent",
  "score": 0.82,
  "risk_level": "high",
  "reasons": [
    "Le contact passe par une adresse email gratuite.",
    "L'offre promet des gains rapides ou sans expérience."
  ],
  "model_version": "heuristique-v0"
}
```

| Champ | Valeurs |
|-------|---------|
| `label` | `legit` si `score < 0.5`, sinon `fraudulent` |
| `score` | 0.0 à 1.0, arrondi à 2 décimales |
| `risk_level` | `low` (< 0.35), `medium` (0.35 à 0.65), `high` (≥ 0.65) |
| `reasons` | liste, éventuellement vide |
| `model_version` | identifiant du modèle |

## Erreurs

| Code | HTTP | Quand |
|------|------|-------|
| `validation_error` | 422 | Offre invalide (`fields` indique les champs) |
| `invalid_token` / `not_authenticated` | 401 | Pas connecté |
| `permission_denied` | 403 | Rôle sans `jobs:classify` |
| `rate_limited` | 429 | Plus de 30 classifications par minute (par IP) |
| `model_unavailable` | 503 | Modèle non chargé ou en erreur (prévu pour le vrai modèle) |

---

## Étapes de mise en œuvre

1. `app/schemas/job.py` : `JobOfferIn`, `ClassificationOut`.
2. `app/services/classifier.py` : `classify(offer: JobOfferIn) -> ClassificationOut`, implémentation heuristique.
3. `app/api/jobs.py` : la route lit `JobOfferIn`, appelle `classify`, renvoie `ClassificationOut` ; `@limiter.limit("30/minute")`.
4. `app/core/errors.py` : code `model_unavailable` (503).

## Brancher le vrai modèle (plus tard)

- Charger le modèle **une fois** au démarrage (pas à chaque requête).
- Remplacer le corps de `classify` ; garder sa signature et `ClassificationOut`.
- Si le modèle n’est pas chargé ou plante : `raise ApiError("model_unavailable")`.
- Mettre à jour `MODEL_VERSION`.

---

## Tests

- Sans token → 401 ; rôle sans `jobs:classify` → 403
- Sans `description` → 422 `validation_error` avec `fields.description`
- Offre « propre » → `legit`, `risk_level` `low`
- Offre avec email gratuit + promesse de gains + pas de salaire → `fraudulent`, `high`, `reasons` non vide
- Même offre deux fois → même résultat

---

## Critères de done

- [x] Schémas `JobOfferIn` / `ClassificationOut` conformes à ce document
- [x] `classify` isolé dans `app/services/classifier.py`
- [x] Route branchée, protégée et rate-limitée
- [x] Code `model_unavailable` dans le catalogue
- [x] Tests ci-dessus passés
