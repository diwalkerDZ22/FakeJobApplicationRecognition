import joblib
import re

print("=== CHARGEMENT DES FICHIERS SAUVEGARDÉS ===")
try:
    model = joblib.load("model.pkl")
    vectorizer = joblib.load("vectorizer.pkl")
    print("Modèle et Vectoriseur chargés avec succès !")
except FileNotFoundError:
    print("Erreur : Assurez-vous que 'model.pkl' et 'vectorizer.pkl' existent dans le dossier.")
    exit()

# Fonction de nettoyage identique à celle de l'entraînement
def clean_text(text):
    text = str(text).lower()
    text = re.sub(r'<[^>]*>', '', text)
    text = re.sub(r'[^\w\s]', '', text)
    text = re.sub(r'\d+', '', text)
    return text

def predict_job(text):
    # 1. Nettoyage
    cleaned = clean_text(text)
    
    # 2. Vectorisation (transform SEUL)
    text_vec = vectorizer.transform([cleaned])
    
    # 3. Calcul des probabilités [P(Légitime), P(Frauduleuse)]
    probabilities = model.predict_proba(text_vec)[0]
    prob_legit = probabilities[0] * 100
    prob_fraud = probabilities[1] * 100
    
    # 4. Prédiction finale (Seuil 50%)
    prediction = model.predict(text_vec)[0]
    
    print("\n--------------------------------------------------")
    print(f"Texte analysé : {text[:80]}...")
    print(f"Score Légitime   : {prob_legit:.2f}%")
    print(f"Score Frauduleux : {prob_fraud:.2f}%")
    
    if prediction == 1:
        print("VERDICT : ⚠️ ATTENTION, OFFRE FRAUDULEUSE PROBABLE !")
    else:
        print("VERDICT : ✅ OFFRE LÉGITIME PROBABLE.")
    print("--------------------------------------------------")

# === EXEMPLES DE TEST ===

# Exemple 1 : Offre suspecte (Typique d'une arnaque)
fake_job_sample = """
Data Entry Operator Needed Urgently! Work from home. 
Earn $5000 per week. No experience required. 
Must send money via Western Union or wire transfer to receive equipment kit. 
Contact via Telegram immediately.
"""

# Exemple 2 : Offre légitime classique
legit_job_sample = """
Senior Python Developer - Full Time. 
We are looking for a Software Engineer with 3+ years of experience in Flask, PostgreSQL, and Docker. 
Responsibilities include designing APIs, maintaining backend services, and writing unit tests. 
Competitive salary, health insurance, and paid time off.
"""
# Exemple 3 : Arnaque rédigée de façon très professionnelle (risque de FAUX NÉGATIF)
sneaky_fraud_sample = """
Administrative Coordinator - Global Logistics Partners.
Global Logistics Partners is a leading international company with offices in over 20 countries.
We are seeking a detail-oriented Administrative Coordinator to join our growing team.
Responsibilities include processing client payments, coordinating shipments, and maintaining records.
Requirements: Bachelor's degree preferred, strong communication skills, proficiency in Microsoft Office.
Successful candidates will receive a company laptop. A refundable processing fee is required
before the onboarding interview. Interviews are conducted exclusively via instant messaging.
"""

# Exemple 4 : Arnaque moderne type "tâches en ligne" (risque de FAUX NÉGATIF)
modern_scam_sample = """
Online Product Rating Assistant. Part time, flexible hours, 100% remote.
Boost app rankings by completing simple tasks, 30 minutes per day.
Daily salary paid in USDT. Join our WhatsApp group to start immediately.
"""

# Exemple 5 : Offre légitime qui ressemble à une arnaque (risque de FAUX POSITIF)
suspicious_legit_sample = """
Data Entry Clerk - Remote.
Our company, a registered healthcare billing firm, is hiring part time data entry clerks.
Work from home with flexible hours. No experience required, full training provided.
Paid weekly at 18 dollars per hour via direct deposit. Equipment provided by the company.
Apply through our official careers page.
"""


print("\n=== TEST 1 : OFFRE SUSPECTE ===")
predict_job(fake_job_sample)

print("\n=== TEST 2 : OFFRE LÉGITIME ===")
predict_job(legit_job_sample)

print("\n=== TEST 3 : ARNAQUE PROFESSIONNELLE ===")
predict_job(sneaky_fraud_sample)

print("\n=== TEST 4 : ARNAQUE MODERNE (USDT / WHATSAPP) ===")
predict_job(modern_scam_sample)

print("\n=== TEST 5 : OFFRE LÉGITIME SUSPECTE ===")
predict_job(suspicious_legit_sample)