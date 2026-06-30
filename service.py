"""
service.py — Service BentoML pour la prédiction de consommation d'énergie.

Ce fichier définit l'API REST exposant le modèle de prédiction.
L'utilisateur envoie les caractéristiques structurelles de son bâtiment
et reçoit une estimation de la consommation d'énergie annuelle.

Usage :
    bentoml serve service:EnergyPredictionService

Swagger UI disponible à : http://localhost:3000
"""

import bentoml
import numpy as np
from schemas import BuildingInput, PredictionOutput
from preprocessing import preprocess_input


# ============================================================
# Chargement du modèle depuis le Model Store BentoML
# ============================================================

model_ref = bentoml.sklearn.get("seattle_energy_model:latest")
model_pipeline = model_ref.load_model()
model_metadata: dict = model_ref.info.metadata


# ============================================================
# Définition du Service BentoML
# ============================================================

@bentoml.service(
    name="seattle_energy_prediction",
    traffic={"timeout": 60},
    resources={"cpu": "1"},
    http={
        "cors": {
            "enabled": True,
            "access_control_allow_origins": ["*"],
            "access_control_allow_methods": ["GET", "POST", "OPTIONS"],
            "access_control_allow_headers": ["*"],
            "access_control_max_age": 1200,
        }
    },
)
class EnergyPredictionService:
    """
    API de prédiction de la consommation d'énergie des bâtiments de Seattle.

    Cette API permet à un citoyen propriétaire d'un bâtiment non résidentiel
    de saisir les caractéristiques structurelles de son bâtiment et d'obtenir
    une estimation de la consommation annuelle d'énergie.

    Modèle : RandomForest optimisé par GridSearchCV
    Données d'entraînement : Seattle Building Energy Benchmarking 2016
    """

    @bentoml.api()
    def predict(self, input_data: BuildingInput) -> PredictionOutput:
        """
        Prédit la consommation d'énergie annuelle d'un bâtiment.

        Parameters
        ----------
        input_data : BuildingInput
            Caractéristiques structurelles du bâtiment (validées par Pydantic).

        Returns
        -------
        PredictionOutput
            Prédiction en kBtu, kWh et MWh + informations du modèle.
        """
        # --- 1. Preprocessing : transformation des données brutes ---
        df_features = preprocess_input(input_data)

        # --- 2. Inférence : prédiction via le pipeline sklearn ---
        # Le modèle prédit en échelle log (log1p) — inverser avec expm1
        prediction_log = model_pipeline.predict(df_features)[0]
        prediction_kbtu = np.expm1(prediction_log)

        # Sécurité : la consommation ne peut pas être négative
        prediction_kbtu = max(0.0, float(prediction_kbtu))

        # --- 3. Conversions d'unités pour lisibilité ---
        prediction_kwh = prediction_kbtu * 0.293071  # 1 kBtu = 0.293071 kWh
        prediction_mwh = prediction_kwh / 1000

        # --- 4. Construction de la réponse ---
        return PredictionOutput(
            predicted_energy_kbtu=round(prediction_kbtu, 2),
            predicted_energy_kwh=round(prediction_kwh, 2),
            predicted_energy_mwh=round(prediction_mwh, 2),
            model_info={
                "algorithm": model_metadata.get("algorithm", "RandomForest"),
                "R2_test": model_metadata.get("metrics", {}).get("R2_test", "N/A"),
                "MAE_test_kBtu": model_metadata.get("metrics", {}).get(
                    "MAE_test_kBtu", "N/A"
                ),
                "training_data": model_metadata.get("training_data", "N/A"),
            },
            input_summary={
                "property_type": input_data.property_type.value,
                "year_built": input_data.year_built,
                "total_surface_sqft": input_data.property_gfa_total,
                "floors": input_data.number_of_floors,
                "neighborhood": input_data.neighborhood.value,
                "energy_sources": {
                    "electricity": input_data.has_electricity,
                    "natural_gas": input_data.has_natural_gas,
                    "steam": input_data.has_steam,
                },
            },
        )

    @bentoml.api()
    def model_info(self) -> dict:
        """
        Retourne les informations et métriques du modèle déployé.
        Endpoint utile pour le monitoring et la transparence.
        """
        return {
            "model_name": "seattle_energy_model",
            "model_tag": str(model_ref.tag),
            "metadata": model_metadata,
            "description": (
                "Modèle de prédiction de la consommation annuelle d'énergie "
                "des bâtiments non résidentiels de Seattle, basé sur leurs "
                "caractéristiques structurelles."
            ),
        }
