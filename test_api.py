"""
test_api.py — Tests de l'API de prédiction d'énergie.

Ce script teste l'API de deux manières :
1. Tests unitaires de la validation Pydantic (sans serveur)
2. Tests de l'endpoint via requêtes HTTP (serveur lancé)

Usage :
    # Tests de validation uniquement (sans serveur) :
    python test_api.py --validation-only

    # Tests complets (serveur BentoML lancé au préalable) :
    python test_api.py
"""

import json
import sys
import requests

# ============================================================
# 1. TESTS DE VALIDATION PYDANTIC
# ============================================================


def test_validation():
    """Tests unitaires des schémas de validation."""
    from schemas import BuildingInput
    from preprocessing import preprocess_input

    print("=" * 60)
    print("  TESTS DE VALIDATION PYDANTIC")
    print("=" * 60)

    # --- Test 1 : Requête valide standard ---
    print("\n✅ Test 1 : Requête valide (hôtel Downtown)")
    try:
        building = BuildingInput(
            property_type="Hotel",
            year_built=1960,
            number_of_floors=12,
            property_gfa_total=90000,
            property_gfa_parking=5000,
            number_of_buildings=1,
            neighborhood="DOWNTOWN",
            zip_code="98101",
            council_district=7,
            number_of_use_types=2,
            has_electricity=True,
            has_natural_gas=True,
            has_steam=False,
        )
        df = preprocess_input(building)
        print(f"   → DataFrame shape : {df.shape}")
        print(f"   → Colonnes : {df.columns.tolist()}")
        print(f"   → BuildingAge = {df['BuildingAge'].values[0]}")
        print(f"   → LogGFATotal = {df['LogGFATotal'].values[0]:.2f}")
        print(f"   → ParkingRatio = {df['ParkingRatio'].values[0]:.4f}")
        print("   PASS ✅")
    except Exception as e:
        print(f"   FAIL ❌ : {e}")

    # --- Test 2 : Requête valide (entrepôt) ---
    print("\n✅ Test 2 : Requête valide (entrepôt industriel)")
    try:
        building = BuildingInput(
            property_type="Warehouse",
            year_built=1985,
            number_of_floors=2,
            property_gfa_total=150000,
            property_gfa_parking=20000,
            number_of_buildings=3,
            neighborhood="GREATER DUWAMISH",
            zip_code="98108",
            council_district=2,
            number_of_use_types=1,
            has_electricity=True,
            has_natural_gas=True,
            has_steam=False,
        )
        df = preprocess_input(building)
        print(f"   → NbEnergySources = {df['NbEnergySources'].values[0]}")
        print(f"   → IsMultiUse = {df['IsMultiUse'].values[0]}")
        print("   PASS ✅")
    except Exception as e:
        print(f"   FAIL ❌ : {e}")

    # --- Test 3 : Surface parking > surface totale (doit échouer) ---
    print("\n❌ Test 3 : Parking > surface totale (rejet attendu)")
    try:
        BuildingInput(
            property_type="Warehouse",
            year_built=2000,
            number_of_floors=1,
            property_gfa_total=50000,
            property_gfa_parking=60000,  # > total !
            neighborhood="BALLARD",
            zip_code="98107",
            council_district=6,
        )
        print("   FAIL ❌ : La validation aurait dû rejeter cette requête")
    except Exception as e:
        print(f"   Erreur capturée : {e}")
        print("   PASS ✅ (rejet correct)")

    # --- Test 4 : Aucune source d'énergie (doit échouer) ---
    print("\n❌ Test 4 : Aucune source d'énergie (rejet attendu)")
    try:
        BuildingInput(
            property_type="Large Office",
            year_built=2010,
            number_of_floors=20,
            property_gfa_total=200000,
            property_gfa_parking=30000,
            neighborhood="DOWNTOWN",
            zip_code="98101",
            council_district=7,
            has_electricity=False,
            has_natural_gas=False,
            has_steam=False,
        )
        print("   FAIL ❌ : La validation aurait dû rejeter cette requête")
    except Exception as e:
        print(f"   Erreur capturée : {e}")
        print("   PASS ✅ (rejet correct)")

    # --- Test 5 : Code postal invalide (doit échouer) ---
    print("\n❌ Test 5 : Code postal invalide (rejet attendu)")
    try:
        BuildingInput(
            property_type="Hotel",
            year_built=1990,
            number_of_floors=5,
            property_gfa_total=40000,
            property_gfa_parking=5000,
            neighborhood="DOWNTOWN",
            zip_code="75001",  # Paris, pas Seattle !
            council_district=7,
        )
        print("   FAIL ❌ : La validation aurait dû rejeter cette requête")
    except Exception as e:
        print(f"   Erreur capturée : {e}")
        print("   PASS ✅ (rejet correct)")

    # --- Test 6 : Gratte-ciel d'un étage (doit échouer) ---
    print("\n❌ Test 6 : Surface incohérente pour 1 étage (rejet attendu)")
    try:
        BuildingInput(
            property_type="Large Office",
            year_built=2000,
            number_of_floors=1,
            property_gfa_total=600000,  # 600k sf sur 1 étage !
            property_gfa_parking=0,
            neighborhood="DOWNTOWN",
            zip_code="98101",
            council_district=7,
        )
        print("   FAIL ❌ : La validation aurait dû rejeter cette requête")
    except Exception as e:
        print(f"   Erreur capturée : {e}")
        print("   PASS ✅ (rejet correct)")

    # --- Test 7 : Année irréaliste (doit échouer) ---
    print("\n❌ Test 7 : Année de construction future (rejet attendu)")
    try:
        BuildingInput(
            property_type="Hotel",
            year_built=2030,  # Futur !
            number_of_floors=10,
            property_gfa_total=80000,
            property_gfa_parking=5000,
            neighborhood="DOWNTOWN",
            zip_code="98101",
            council_district=7,
        )
        print("   FAIL ❌ : La validation aurait dû rejeter cette requête")
    except Exception as e:
        print(f"   Erreur capturée : {e}")
        print("   PASS ✅ (rejet correct)")

    print("\n" + "=" * 60)
    print("  TESTS DE VALIDATION TERMINÉS")
    print("=" * 60)


# ============================================================
# 2. TESTS D'INTÉGRATION (avec serveur BentoML)
# ============================================================

API_URL = "http://localhost:3000"


def test_api_predict():
    """Test de l'endpoint /predict avec une requête valide."""
    print("\n📡 Test endpoint /predict ...")

    payload = {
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
        "has_electricity": True,
        "has_natural_gas": True,
        "has_steam": False,
    }

    try:
        response = requests.post(
            f"{API_URL}/predict",
            json={"input_data": payload},
            headers={"Content-Type": "application/json"},
        )
        print(f"   Status : {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"   Prédiction : {result['predicted_energy_kbtu']:,.0f} kBtu")
            print(f"                {result['predicted_energy_mwh']:,.1f} MWh")
            print("   PASS ✅")
        else:
            print(f"   Erreur : {response.text}")
            print("   FAIL ❌")
    except requests.ConnectionError:
        print("   ⚠️ Serveur non accessible. Lancez : bentoml serve service:EnergyPredictionService")


def test_api_invalid():
    """Test de l'endpoint /predict avec une requête invalide."""
    print("\n📡 Test endpoint /predict (requête invalide) ...")

    payload = {
        "property_type": "Hotel",
        "year_built": 1960,
        "number_of_floors": 12,
        "property_gfa_total": 90000,
        "property_gfa_parking": 200000,  # > total → invalide
        "neighborhood": "DOWNTOWN",
        "zip_code": "98101",
        "council_district": 7,
    }

    try:
        response = requests.post(
            f"{API_URL}/predict",
            json={"input_data": payload},
            headers={"Content-Type": "application/json"},
        )
        print(f"   Status : {response.status_code}")
        if response.status_code != 200:
            print(f"   Rejet correct : {response.text[:200]}")
            print("   PASS ✅")
        else:
            print("   FAIL ❌ : La requête invalide n'a pas été rejetée")
    except requests.ConnectionError:
        print("   ⚠️ Serveur non accessible.")


def test_api_model_info():
    """Test de l'endpoint /model_info."""
    print("\n📡 Test endpoint /model_info ...")

    try:
        response = requests.post(f"{API_URL}/model_info")
        print(f"   Status : {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"   Modèle : {result.get('model_tag', 'N/A')}")
            print("   PASS ✅")
    except requests.ConnectionError:
        print("   ⚠️ Serveur non accessible.")


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    if "--validation-only" in sys.argv:
        test_validation()
    else:
        test_validation()
        print("\n\n" + "=" * 60)
        print("  TESTS D'INTÉGRATION (API)")
        print("=" * 60)
        test_api_predict()
        test_api_invalid()
        test_api_model_info()
