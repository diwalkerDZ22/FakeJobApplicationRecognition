import pandas as pd
import re
import joblib
import csv
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report

print("=== ÉTAPE 1 : CHARGEMENT DU DATASET ===")
try:
    df = pd.read_csv(
        "fake_job_postings.csv", 
        sep=',', 
        on_bad_lines='skip', 
        low_memory=False
    )
    
    # Nettoyage des noms de colonnes
    df.columns = [col.replace('"', '').split(';')[0].strip().lower() for col in df.columns]
    
    print(f"Dataset chargé avec succès ! Nombre d'offres : {len(df)}")
except FileNotFoundError:
    print("Erreur : Le fichier 'fake_job_postings.csv' est introuvable.")
    exit()
except Exception as e:
    print(f"Erreur lors de la lecture du CSV : {e}")
    exit()

print("\n=== ÉTAPE 2 : PRÉPARATION ET NETTOYAGE DES DONNÉES ===")

# Extraction robuste de la classe (extrait le premier 0 ou 1 trouvé dans la chaîne)
df['fraudulent_clean'] = df['fraudulent'].astype(str).str.extract(r'([01])')

# Supprime uniquement les lignes où aucun 0 ou 1 n'a pu être extrait
df = df.dropna(subset=['fraudulent_clean']).copy()
df['fraudulent'] = df['fraudulent_clean'].astype(int)

# Vérification de la distribution réelle (attendu : ~17 000 légitimes et ~800 frauduleuses)
class_counts = df['fraudulent'].value_counts()
print(f"Distribution réelle des classes retenues :\n{class_counts}")

# Fusion des colonnes textuelles
title = df['title'] if 'title' in df.columns else ''
profile = df['company_profile'] if 'company_profile' in df.columns else ''
desc = df['description'] if 'description' in df.columns else ''
req = df['requirements'] if 'requirements' in df.columns else ''

df['text'] = (
    title.astype(str).fillna('') + ' ' + 
    profile.astype(str).fillna('') + ' ' + 
    desc.astype(str).fillna('') + ' ' + 
    req.astype(str).fillna('')
)

def clean_text(text):
    text = str(text).lower()
    text = re.sub(r'<[^>]*>', '', text)       # Supprime le HTML
    text = re.sub(r'[^\w\s]', '', text)       # Supprime la ponctuation
    text = re.sub(r'\d+', '', text)           # Supprime les chiffres
    return text

print("Nettoyage du texte en cours...")
df['cleaned_text'] = df['text'].apply(clean_text)
# ===== VÉRIFICATION DU NETTOYAGE (à ajouter) =====
print("\n--- VÉRIFICATION DU NETTOYAGE ---")

# 1. Avant / après sur la première offre
print("\n[Texte AVANT nettoyage]")
print(df['text'].iloc[0][:300])
print("\n[Texte APRÈS nettoyage]")
print(df['cleaned_text'].iloc[0][:300])

# 2. Combien d'offres contiennent le mot parasite "nan" (avant et après nettoyage)
nb_nan_avant = df['text'].str.contains(r'\bnan\b', case=False).sum()
nb_nan_apres = df['cleaned_text'].str.contains(r'\bnan\b').sum()
print(f"\nOffres contenant le mot 'nan' (avant nettoyage) : {nb_nan_avant} sur {len(df)}")
print(f"Offres contenant le mot 'nan' (après nettoyage) : {nb_nan_apres} sur {len(df)}")

# 3. Combien de cases étaient vraiment vides dans chaque colonne texte
print("\nCases vides (NaN) par colonne d'origine :")
print(df[['title', 'company_profile', 'description', 'requirements']].isna().sum())

# 4. Le "nan" est-il plus fréquent dans les fausses offres ?
print("\nPart d'offres avec 'nan', selon la classe (0 = légitime, 1 = frauduleuse) :")
print(df.groupby('fraudulent')['cleaned_text'].apply(lambda s: s.str.contains(r'\bnan\b').mean()))

# 5. Longueur moyenne du texte avant / après (montre ce que le nettoyage a retiré)
print(f"\nLongueur moyenne avant : {df['text'].str.len().mean():.0f} caractères")
print(f"Longueur moyenne après : {df['cleaned_text'].str.len().mean():.0f} caractères")
print("=" * 40)

X = df['cleaned_text']
y = df['fraudulent']

# Séparation train / test (80% / 20%)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

print("\n=== ÉTAPE 3 : VECTORISATION (TF-IDF) ===")
vectorizer = TfidfVectorizer(max_features=5000, stop_words='english')
X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec = vectorizer.transform(X_test)

print("\n=== ÉTAPE 4 : ENTRAÎNEMENT DU MODÈLE ===")
model = LogisticRegression(class_weight='balanced', max_iter=1000, random_state=42)
model.fit(X_train_vec, y_train)

# Évaluation du modèle
y_pred = model.predict(X_test_vec)
print("\n--- Rapport de classification ---")
print(classification_report(y_test, y_pred, target_names=['Légitime (0)', 'Frauduleuse (1)']))

print("\n=== ÉTAPE 5 : SAUVEGARDE DES ARTEFACTS ===")
joblib.dump(model, "model.pkl")
joblib.dump(vectorizer, "vectorizer.pkl")
print("\nSuccès ! 'model.pkl' et 'vectorizer.pkl' ont été générés sur l'ensemble du dataset.")