# SENTINEL-AUTH
**Prototype MFA & Détection d'anomalies IA** — Hackathon AI-DAY 2024

## Stack
- **Backend** : FastAPI + JWT (HS256) + pyotp (TOTP/MFA)
- **IA** : scikit-learn IsolationForest (4 modèles : comportement, géoloc, fréquence, global)
- **Frontend** : HTML/CSS/JS vanilla
- **Infra** : Docker + Docker Compose

## Lancer le projet

```bash
# Cloner / se placer dans le dossier
cd sentinel-auth

# Construire et démarrer
docker compose up --build

# Frontend → http://localhost:3000
# Backend API → http://localhost:8000
# Docs Swagger → http://localhost:8000/docs
```

## Sans Docker (dev)

```bash
cd backend
pip install -r requirements.txt
python main.py
```

Puis ouvrir `frontend/index.html` dans le navigateur.

## Endpoints API

| Méthode | Route | Description |
|---------|-------|-------------|
| POST | `/auth/register` | Créer un compte |
| POST | `/auth/login` | Login → JWT |
| POST | `/auth/mfa/setup` | Générer QR code TOTP |
| POST | `/auth/mfa/verify` | Valider code TOTP |
| GET  | `/auth/me` | Infos utilisateur |
| POST | `/analyze` | Analyser une tentative (IA) |
| GET  | `/stats` | Statistiques globales |
| GET  | `/health` | Santé de l'API |

## Architecture IA

Les 4 modèles `IsolationForest` sont entraînés au démarrage sur des données simulant un comportement normal (horaires bureau, géoloc stable, fréquence faible). Chaque tentative de login est scorée sur :

- **Comportement** : heure + minute + jour de semaine
- **Fréquence** : nb requêtes par IP sur 60s
- **Géolocalisation** : score d'anomalie géo (0 = normal, 1 = suspect)
- **Global** : combinaison des 4 features

Un score > 0.7 → BLOQUÉ | > 0.45 → ALERTE | sinon → OK
