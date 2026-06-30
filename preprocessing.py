"""
preprocessing.py — Transformation des données utilisateur en features pour le modèle.

Ce module réplique exactement le feature engineering du notebook d'entraînement.
Il transforme les données brutes de l'utilisateur (via BuildingInput)
en un DataFrame Pandas prêt pour le pipeline sklearn.
"""

import numpy as np
import pandas as pd
from schemas import BuildingInput


# Ordre exact des colonnes attendues par le pipeline (identique à l'entraînement)
FEATURE_COLUMNS = [
    "ZipCode",
    "CouncilDistrictCode",
    "Neighborhood",
    "NumberofBuildings",
    "NumberofFloors",
    "PropertyGFATotal",
    "PropertyGFAParking",
    "ParkingRatio",
    "LogGFATotal",
    "GFAPerFloor",
    "BuildingAge",
    "AgeBin",
    "NbUsages",
    "IsMultiUse",
    "PropertyTypeGrouped",
    "HasSteam",
    "HasGas",
    "HasElectricity",
    "NbEnergySources",
]

# Tranches d'âge (identiques à l'entraînement)
AGE_BINS = [0, 20, 40, 60, 80, 200]
AGE_LABELS = ["0-20 ans", "21-40 ans", "41-60 ans", "61-80 ans", "80+ ans"]


def preprocess_input(building: BuildingInput) -> pd.DataFrame:
    """
    Transforme un BuildingInput validé en DataFrame prêt pour le modèle.

    Cette fonction réplique le feature engineering du notebook :
    1. Calcul des features dérivées (ratios, log, âge, etc.)
    2. Encodage des binaires (sources d'énergie)
    3. Assemblage dans l'ordre exact attendu par le pipeline

    Parameters
    ----------
    building : BuildingInput
        Données validées par Pydantic.

    Returns
    -------
    pd.DataFrame
        DataFrame d'une seule ligne, colonnes dans l'ordre FEATURE_COLUMNS.
    """
    # --- 1. Features brutes ---
    gfa_total = building.property_gfa_total
    gfa_parking = building.property_gfa_parking
    gfa_building = gfa_total - gfa_parking
    n_floors = building.number_of_floors

    # --- 2. Features dérivées (identiques au notebook) ---
    parking_ratio = gfa_parking / gfa_total if gfa_total > 0 else 0.0
    log_gfa_total = np.log1p(gfa_total)
    gfa_per_floor = gfa_building / n_floors if n_floors > 0 else 0.0
    building_age = 2016 - building.year_built  # Référence = année du dataset

    # Tranche d'âge
    age_bin = pd.cut(
        [building_age], bins=AGE_BINS, labels=AGE_LABELS
    )[0]
    age_bin = str(age_bin) if pd.notna(age_bin) else "80+ ans"

    # Multi-usage
    nb_usages = building.number_of_use_types
    is_multi_use = 1 if nb_usages > 1 else 0

    # Sources d'énergie (binaires)
    has_steam = int(building.has_steam)
    has_gas = int(building.has_natural_gas)
    has_electricity = int(building.has_electricity)
    nb_energy_sources = has_steam + has_gas + has_electricity

    # --- 3. Assemblage du DataFrame ---
    row = {
        "ZipCode": str(building.zip_code) + ".0",  # Format identique au dataset
        "CouncilDistrictCode": building.council_district,
        "Neighborhood": building.neighborhood.value,
        "NumberofBuildings": building.number_of_buildings,
        "NumberofFloors": n_floors,
        "PropertyGFATotal": gfa_total,
        "PropertyGFAParking": gfa_parking,
        "ParkingRatio": parking_ratio,
        "LogGFATotal": log_gfa_total,
        "GFAPerFloor": gfa_per_floor,
        "BuildingAge": building_age,
        "AgeBin": age_bin,
        "NbUsages": nb_usages,
        "IsMultiUse": is_multi_use,
        "PropertyTypeGrouped": building.property_type.value,
        "HasSteam": has_steam,
        "HasGas": has_gas,
        "HasElectricity": has_electricity,
        "NbEnergySources": nb_energy_sources,
    }

    df = pd.DataFrame([row])

    # Vérification de l'ordre des colonnes
    df = df[FEATURE_COLUMNS]

    return df
