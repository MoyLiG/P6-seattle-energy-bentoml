# 🏢 Seattle Energy Prediction API — Guide de Déploiement

Prédiction de la consommation énergétique des bâtiments non résidentiels de
Seattle, servie par une API BentoML déployée sur Google Cloud Run.

## Modèle servi

### Choix du modèle

![Comparaison des modèles — R² Train/Test, MAE et diagnostic d'overfit](docs/slides/comparaison-modeles.png)

Quatre modèles comparés à une baseline `DummyRegressor`. Le **Random Forest**
est retenu sur le R² Test (0.70), en assumant un overfit visible à l'écart entre
R² Train (0.96) et R² Test (0.70). MAE de 2.88M kBtu, soit 1.8× mieux que la
baseline.

### Réglage des hyperparamètres

![Optimisation GridSearchCV — grille de recherche et métriques finales](docs/slides/optimisation-gridsearchcv.png)

`GridSearchCV` combiné à une transformation `log(target)` : l'écart Train/Test
tombe de 0.32 à 0.14. Le R² Test perd 4 points (0.70 → 0.66) mais le modèle
généralise nettement mieux — c'est cette version qui est déployée
(cf. `save_model.py`).

Métriques finales : **R² Test 0.66** · **MAE 3.08M kBtu** · **RMSE 6.87M kBtu**.

> Démarche complète dans le [support de soutenance](docs/Le_Gall_Morgan_2_presentation_032026.pdf)
> et le [notebook](Le_Gall_Morgan_1_notebook_032026.ipynb).

## Architecture du projet

```
api_bentoml/
├── service.py           # Service BentoML principal (endpoints /predict et /model_info)
├── schemas.py           # Validation Pydantic (BuildingInput, PredictionOutput)
├── preprocessing.py     # Feature engineering (transformation données brutes → features modèle)
├── save_model.py        # Script de sauvegarde du modèle dans le Model Store BentoML
├── test_api.py          # Tests de validation et tests d'intégration
├── bentofile.yaml       # Configuration de build (Bento / Docker)
└── README.md            # Ce fichier
```

## Prérequis

```bash
pip install bentoml scikit-learn pandas numpy pydantic requests
```

## Étape 1 — Sauvegarder le modèle dans BentoML

```bash
# Depuis le répertoire api_bentoml/
# Le fichier best_model.pkl doit être dans le même répertoire
python save_model.py

# Vérification
bentoml models list
```

## Étape 2 — Tester la validation (sans serveur)

```bash
python test_api.py --validation-only
```

## Étape 3 — Lancer le serveur en local

```bash
bentoml serve service:EnergyPredictionService

# Swagger UI disponible sur : http://localhost:3000
```

## Étape 4 — Tester l'API complète

```bash
# Dans un autre terminal :
python test_api.py

# Ou manuellement avec curl :
curl -X POST http://localhost:3000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "property_type": "Hotel",
    "year_built": 1960,
    "number_of_floors": 12,
    "property_gfa_total": 90000,
    "property_gfa_parking": 5000,
    "number_of_buildings": 1,
    "neighborhood": "DOWNTOWN",
    "zip_code": "98101",
    "council_district": 7,
    "number_of_use_types": 2,
    "has_electricity": true,
    "has_natural_gas": true,
    "has_steam": false
  }'
```

## Étape 5 — Construire l'image Docker

```bash
# Build du Bento
bentoml build

# Conteneurisation
bentoml containerize seattle_energy_prediction:latest

# Test local du container Docker
docker run -p 3000:3000 seattle_energy_prediction:latest
```

## Étape 6 — Déploiement sur Google Cloud Run

```bash
# 1. Authentification GCP
gcloud auth login
gcloud config set project VOTRE_PROJECT_ID

# 2. Tag et push de l'image vers Google Container Registry
docker tag seattle_energy_prediction:latest gcr.io/VOTRE_PROJECT_ID/seattle-energy-api
docker push gcr.io/VOTRE_PROJECT_ID/seattle-energy-api

# 3. Déploiement sur Cloud Run
gcloud run deploy seattle-energy-api \
  --image gcr.io/VOTRE_PROJECT_ID/seattle-energy-api \
  --port 3000 \
  --region us-west1 \
  --allow-unauthenticated \
  --memory 1Gi \
  --cpu 1

# 4. Récupérer l'URL du service déployé
gcloud run services describe seattle-energy-api --region us-west1 --format="value(status.url)"
```

> ⚠️ **Important** : Pensez à arrêter le service Cloud Run une fois vos tests terminés pour ne pas consommer de crédits inutilement.

## Règles de validation Pydantic

L'API valide les données envoyées selon ces règles :

| Champ | Type | Contraintes |
|-------|------|-------------|
| `property_type` | Enum | 17 types autorisés (Hotel, Warehouse, Large Office, etc.) |
| `year_built` | int | 1800 — 2025 |
| `number_of_floors` | int | 1 — 120 |
| `property_gfa_total` | float | > 0, ≤ 15 000 000 sf |
| `property_gfa_parking` | float | ≥ 0, ≤ 1 000 000 sf |
| `neighborhood` | Enum | 19 quartiers de Seattle |
| `zip_code` | string | Format `98XXX` |
| `council_district` | int | 1 — 7 |

**Règles de cohérence croisée** :
1. Parking ≤ surface totale
2. Surface réaliste pour le nombre d'étages (pas 600 000 sf sur 1 étage)
3. Surface par étage minimale réaliste (≥ 200 sf/étage)
4. Au moins une source d'énergie requise
5. Gratte-ciel > 30 étages impossible avant 1920

## Exemple de réponse API

```json
{
  "predicted_energy_kbtu": 7234521.50,
  "predicted_energy_kwh": 2119843.27,
  "predicted_energy_mwh": 2119.84,
  "model_info": {
    "algorithm": "RandomForestRegressor (optimisé par GridSearchCV)",
    "R2_test": 0.7112,
    "MAE_test_kBtu": 2872904,
    "training_data": "Seattle Building Energy Benchmarking 2016"
  },
  "input_summary": {
    "property_type": "Hotel",
    "year_built": 1960,
    "total_surface_sqft": 90000,
    "floors": 12,
    "neighborhood": "DOWNTOWN",
    "energy_sources": {
      "electricity": true,
      "natural_gas": true,
      "steam": false
    }
  }
}
```
