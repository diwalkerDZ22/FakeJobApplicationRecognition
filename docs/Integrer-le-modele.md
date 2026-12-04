# Intégrer le modèle d'IA

## Modèle en place (tfidf-logreg-v1)

Le modèle de Walid est branché : `backend/models/model.pkl` (régression logistique, `class_weight="balanced"`) et `backend/models/vectorizer.pkl` (TF-IDF, 5 000 termes), entraînés par `ml/train_model.py`.

```
MODEL_PATH=models/model.pkl
VECTORIZER_PATH=models/vectorizer.pkl
MODEL_VERSION=tfidf-logreg-v1
```

Le texte de l'offre (`title`, `company_profile`, `description`, `requirements`) est préparé par `backend/fakejob/jobs/text.py` (`offer_text`, `clean_text`), **importé aussi par `ml/train_model.py`** : entraînement et application ne peuvent pas diverger. Pour réentraîner : placer le dataset dans `ml/data/fake_job_postings.csv`, puis `cd ml && python train_model.py` (écrit directement dans `backend/models/`) ; `python try_model.py` essaie le modèle sur cinq offres types.

Sans `MODEL_PATH`, `POST /jobs/classify` renvoie un résultat aléatoire (`model_version = "aleatoire-v0"`).

## Autre forme acceptée : un pipeline unique

## Ce que l'application attend

| Exigence | Détail |
|----------|--------|
| Format | Un `Pipeline` (vectoriseur + classifieur) sauvé avec `joblib.dump`, `VECTORIZER_PATH` vide ; ou classifieur + vectoriseur séparés (forme actuelle) |
| Entrée | Une liste de **textes bruts** : le pipeline fait lui-même le nettoyage et la vectorisation (TF-IDF) |
| Sortie | `predict_proba` disponible, classes `0` (réelle) et `1` (frauduleuse), comme la colonne `fraudulent` du dataset |
| Texte | Construit par `offer_text()` (`backend/fakejob/jobs/classifier.py`) : `title`, `company_profile`, `description`, `requirements`, `benefits` joints par un espace, champs vides ignorés. **Construire le texte d'entraînement de la même façon.** |
| Versions | Entraîner avec **scikit-learn 1.9.1** (celle de `backend/requirements.txt`) : un pickle d'une autre version peut refuser de se charger |

Le nettoyage du texte (minuscules, ponctuation, HTML...) doit être **dans le pipeline** (paramètres du `TfidfVectorizer` ou `FunctionTransformer`), pas fait à part dans le notebook : sinon l'application ne le refera pas.

## Exemple d'entraînement (notebook)

```python
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

df = pd.read_csv("ml/data/fake_job_postings.csv")   # Kaggle « Real / Fake Job Posting Prediction »
TEXT_FIELDS = ["title", "company_profile", "description", "requirements", "benefits"]
# Même règle que offer_text() : champs vides ignorés, séparés par un espace
X = df[TEXT_FIELDS].fillna("").apply(lambda row: " ".join(v for v in row if v), axis=1)
y = df["fraudulent"]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)

pipeline = make_pipeline(
    TfidfVectorizer(lowercase=True, strip_accents="unicode", stop_words="english", max_features=50_000, ngram_range=(1, 2)),
    LogisticRegression(class_weight="balanced", max_iter=1000),   # déséquilibre des classes : pondération
)
pipeline.fit(X_train, y_train)

y_pred = pipeline.predict(X_test)
print(accuracy_score(y_test, y_pred))
print(classification_report(y_test, y_pred, digits=3))   # précision, rappel, F1
print(confusion_matrix(y_test, y_pred))

joblib.dump(pipeline, "backend/models/tfidf-logreg-v1.joblib")
```

Le modèle de Walid peut être différent (autre classifieur, sous-échantillonnage...) : seules les exigences du tableau comptent.

## Brancher le modèle

1. Copier le fichier dans `backend/models/` (ex. `backend/models/tfidf-logreg-v1.joblib`).
2. Dans `backend/.env` :

   ```
   MODEL_PATH=models/tfidf-logreg-v1.joblib
   MODEL_VERSION=tfidf-logreg-v1        # facultatif : par défaut le nom du fichier
   ```

3. Redémarrer le backend. Le log affiche `Modèle chargé : ...` ; un fichier invalide **empêche le démarrage** (erreur claire plutôt que des résultats faux).
4. Tester : Swagger `POST /jobs/classify`, ou la page « Analyser une offre ». `model_version` doit afficher la version du modèle.

Le modèle est chargé **une seule fois** au démarrage ; s'il plante pendant une analyse, l'API renvoie `503 model_unavailable`.

## Livrables du sujet (étapes 1 et 2)

À mettre dans `ml/` :

- `ml/entrainement.ipynb` : étude des colonnes et de la répartition des classes, nettoyage, valeurs manquantes, découpage train / test, entraînement, traitement du déséquilibre.
- Les métriques : exactitude, précision, rappel, F1, matrice de confusion (dans le notebook, et un résumé dans le rapport).
- Le dataset (`ml/data/`) n'est **pas** versionné (fichier lourd, déjà sur Kaggle).

## Vérifier

```bash
cd backend
python -m pytest tests/test_model.py      # chargement d'un pipeline TF-IDF + régression logistique
```
