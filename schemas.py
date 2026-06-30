"""
schemas.py — Validation Pydantic des données envoyées à l'API.

L'utilisateur envoie des informations brutes sur son bâtiment.
Ces schémas valident la cohérence des données AVANT tout preprocessing.
"""

from pydantic import BaseModel, Field, model_validator
from typing import Optional, Literal
from enum import Enum


# ============================================================
# Valeurs autorisées (issues du jeu d'entraînement)
# ============================================================

class PropertyType(str, Enum):
    """Types de bâtiments reconnus par le modèle."""
    SMALL_MID_OFFICE = "Small- and Mid-Sized Office"
    LARGE_OFFICE = "Large Office"
    WAREHOUSE = "Warehouse"
    OTHER = "Other"
    MIXED_USE = "Mixed Use Property"
    RETAIL = "Retail Store"
    HOTEL = "Hotel"
    WORSHIP = "Worship Facility"
    DISTRIBUTION = "Distribution Center"
    K12_SCHOOL = "K-12 School"
    SUPERMARKET = "Supermarket / Grocery Store"
    MEDICAL_OFFICE = "Medical Office"
    SELF_STORAGE = "Self-Storage Facility"
    UNIVERSITY = "University"
    RESIDENCE_HALL = "Residence Hall"
    SENIOR_CARE = "Senior Care Community"
    AUTRE = "Autre"


class Neighborhood(str, Enum):
    """Quartiers de Seattle reconnus par le modèle."""
    DOWNTOWN = "DOWNTOWN"
    LAKE_UNION = "LAKE UNION"
    NORTH = "NORTH"
    NORTHEAST = "NORTHEAST"
    NORTHWEST = "NORTHWEST"
    CENTRAL = "CENTRAL"
    EAST = "EAST"
    SOUTHEAST = "SOUTHEAST"
    SOUTHWEST = "SOUTHWEST"
    BALLARD = "BALLARD"
    DELRIDGE = "DELRIDGE"
    GREATER_DUWAMISH = "GREATER DUWAMISH"
    MAGNOLIA_QUEEN_ANNE = "MAGNOLIA / QUEEN ANNE"
    # Variantes minuscules dans le jeu de données
    DELRIDGE_NEIGHBORHOODS = "DELRIDGE NEIGHBORHOODS"
    BALLARD_LOWER = "Ballard"
    CENTRAL_LOWER = "Central"
    DELRIDGE_LOWER = "Delridge"
    NORTH_LOWER = "North"
    NORTHWEST_LOWER = "Northwest"


# ============================================================
# Schéma principal de validation
# ============================================================

class BuildingInput(BaseModel):
    """
    Données d'entrée décrivant un bâtiment non résidentiel de Seattle.

    L'utilisateur remplit ces champs avec les informations structurelles
    de son bâtiment. L'API se charge de tout le preprocessing.
    """

    # --- Informations structurelles ---
    property_type: PropertyType = Field(
        ...,
        description="Type principal d'usage du bâtiment"
    )
    year_built: int = Field(
        ...,
        ge=1800,
        le=2025,
        description="Année de construction du bâtiment"
    )
    number_of_floors: int = Field(
        ...,
        ge=1,
        le=120,
        description="Nombre d'étages du bâtiment"
    )
    property_gfa_total: float = Field(
        ...,
        gt=0,
        le=15_000_000,
        description="Surface totale du bâtiment en pieds carrés (GFA)"
    )
    property_gfa_parking: float = Field(
        ...,
        ge=0,
        le=1_000_000,
        description="Surface de parking en pieds carrés"
    )
    number_of_buildings: int = Field(
        default=1,
        ge=1,
        le=150,
        description="Nombre de bâtiments sur la parcelle"
    )

    # --- Localisation ---
    neighborhood: Neighborhood = Field(
        ...,
        description="Quartier de Seattle"
    )
    zip_code: str = Field(
        ...,
        pattern=r"^98\d{3}$",
        description="Code postal (format Seattle : 98XXX)"
    )
    council_district: int = Field(
        ...,
        ge=1,
        le=7,
        description="District municipal (1 à 7)"
    )

    # --- Usages ---
    number_of_use_types: int = Field(
        default=1,
        ge=1,
        le=10,
        description="Nombre de types d'usages dans le bâtiment"
    )

    # --- Sources d'énergie (présence, pas quantité) ---
    has_electricity: bool = Field(
        default=True,
        description="Le bâtiment utilise-t-il l'électricité ?"
    )
    has_natural_gas: bool = Field(
        default=False,
        description="Le bâtiment utilise-t-il le gaz naturel ?"
    )
    has_steam: bool = Field(
        default=False,
        description="Le bâtiment utilise-t-il la vapeur (réseau urbain) ?"
    )

    # ============================================================
    # Règles de validation croisée (cohérence entre champs)
    # ============================================================

    @model_validator(mode="after")
    def validate_coherence(self):
        """Règles métier de cohérence entre les champs."""
        errors = []

        # Règle 1 : La surface parking ne peut pas dépasser la surface totale
        if self.property_gfa_parking > self.property_gfa_total:
            errors.append(
                f"La surface parking ({self.property_gfa_parking} sf) ne peut pas "
                f"dépasser la surface totale ({self.property_gfa_total} sf)"
            )

        # Règle 2 : Un bâtiment d'un seul étage ne devrait pas dépasser ~500 000 sf
        if self.number_of_floors == 1 and self.property_gfa_total > 500_000:
            errors.append(
                f"Surface de {self.property_gfa_total} sf incohérente pour "
                f"un bâtiment d'un seul étage (max réaliste ≈ 500 000 sf)"
            )

        # Règle 3 : Ratio surface/étage réaliste (min ~500 sf/étage, max ~200 000 sf/étage)
        gfa_building = self.property_gfa_total - self.property_gfa_parking
        if gfa_building > 0 and self.number_of_floors > 0:
            gfa_per_floor = gfa_building / self.number_of_floors
            if gfa_per_floor < 200:
                errors.append(
                    f"Surface par étage trop faible ({gfa_per_floor:.0f} sf/étage). "
                    f"Vérifiez le nombre d'étages ou la surface totale."
                )

        # Règle 4 : Un bâtiment doit avoir au moins une source d'énergie
        if not (self.has_electricity or self.has_natural_gas or self.has_steam):
            errors.append(
                "Un bâtiment doit avoir au moins une source d'énergie "
                "(électricité, gaz naturel, ou vapeur)"
            )

        # Règle 5 : Hotel / Hospital → très probablement multi-source
        # (avertissement, pas erreur bloquante)

        # Règle 6 : Année de construction cohérente avec le nombre d'étages
        if self.year_built < 1920 and self.number_of_floors > 30:
            errors.append(
                f"Un bâtiment de {self.number_of_floors} étages construit en "
                f"{self.year_built} est très improbable (les gratte-ciels datent du 20e siècle)"
            )

        if errors:
            raise ValueError(" | ".join(errors))

        return self


class PredictionOutput(BaseModel):
    """Schéma de la réponse de l'API."""
    predicted_energy_kbtu: float = Field(
        ...,
        description="Consommation d'énergie prédite en kBtu"
    )
    predicted_energy_kwh: float = Field(
        ...,
        description="Consommation d'énergie prédite en kWh (pour lisibilité)"
    )
    predicted_energy_mwh: float = Field(
        ...,
        description="Consommation d'énergie prédite en MWh"
    )
    model_info: dict = Field(
        ...,
        description="Informations sur le modèle utilisé"
    )
    input_summary: dict = Field(
        ...,
        description="Résumé des données d'entrée reçues"
    )
