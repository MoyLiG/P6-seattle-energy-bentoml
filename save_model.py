"""
save_model.py — Sauvegarde du modèle entraîné dans le Model Store BentoML.

Ce script charge le pipeline sklearn sauvegardé en pickle depuis la Partie 1
et l'enregistre dans le Model Store de BentoML avec les métadonnées nécessaires.

Usage :
    python save_model.py

Le modèle sera alors accessible via : bentoml.sklearn.get("seattle_energy_model:latest")
"""

import pickle
import bentoml

# Chemin vers le modèle sauvegardé dans la Partie 1
MODEL_PATH = "best_model.pkl"

# Nom du modèle dans le Model Store BentoML
MODEL_NAME = "seattle_energy_model"


def main():
    # --- 1. Chargement du pipeline sklearn ---
    print(f"Chargement du modèle depuis {MODEL_PATH}...")
    with open(MODEL_PATH, "rb") as f:
        model_data = pickle.load(f)

    pipeline = model_data["pipeline"]
    feature_columns = model_data["feature_columns"]
    num_cols = model_data["num_cols"]
    cat_cols = model_data["cat_cols"]
    metrics = model_data["metrics"]
    best_params = model_data.get("best_params", {})

    print(f"  Pipeline chargé : {type(pipeline).__name__}")
    print(f"  Features : {len(feature_columns)} colonnes")
    print(f"  Métriques : R²={metrics['R2_test']:.4f}, MAE={metrics['MAE_test']:,.0f} kBtu")

    # --- 2. Sauvegarde dans le Model Store BentoML ---
    # On utilise custom_objects pour embarquer les métadonnées avec le modèle
    print(f"\nSauvegarde dans BentoML Model Store sous '{MODEL_NAME}'...")

    bento_model = bentoml.sklearn.save_model(
        MODEL_NAME,
        pipeline,
        custom_objects={
            "feature_columns": feature_columns,
            "num_cols": num_cols,
            "cat_cols": cat_cols,
        },
        metadata={
            "description": "Prédiction de la consommation d'énergie des bâtiments de Seattle",
            "target": "LogSiteEnergyUseWN",
            "log_transform": True,  # target = log1p(SiteEnergyUseWN(kBtu)), inverser avec np.expm1()
            "algorithm": "RandomForestRegressor (optimisé par GridSearchCV + log-transform target)",
            "best_params": best_params,
            "metrics": {
                "R2_test": round(metrics["R2_test"], 4),
                "MAE_test_kBtu": round(metrics["MAE_test"]),
                "RMSE_test_kBtu": round(metrics["RMSE_test"]),
            },
            "training_data": "Seattle Building Energy Benchmarking 2016",
            "n_features": len(feature_columns),
        },
    )

    print(f"\n✅ Modèle sauvegardé avec succès !")
    print(f"   Tag : {bento_model.tag}")
    print(f"   Path : {bento_model.path}")
    print(f"\nPour vérifier : bentoml models list")


if __name__ == "__main__":
    main()
