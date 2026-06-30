"""
fix_and_containerize.py — Patch le bug BentoML et lance bentoml containerize.

Problème : Arguments.construct_args (singledispatchmethod) lève NotImplementedError
pour les types non enregistrés (notamment int) dans BentoML 1.3.x et 1.4.x.

Ce script patche la méthode en mémoire AVANT d'appeler bentoml.container.build(),
sans modifier le code source de BentoML. Même résultat que `bentoml containerize`.

Usage :
    python fix_and_containerize.py                          # tag latest auto-détecté
    python fix_and_containerize.py seattle_energy_prediction:latest
"""

import sys
import subprocess

# ── 1. Patch BentoML (avant tout import de bentoml) ─────────────────────────
print(">>> Patch de BentoML (Arguments.construct_args)...")

from bentoml._internal.container.base import Arguments  # noqa: E402

# Enregistre int comme type valide (converti en string)
@Arguments.construct_args.register(int)
def _int_handler(self, args: int, opt: str = ""):
    if opt:
        self.extend([f"--{opt}", str(args)])
    else:
        self.append(str(args))

# Enregistre float au cas où
@Arguments.construct_args.register(float)
def _float_handler(self, args: float, opt: str = ""):
    if opt:
        self.extend([f"--{opt}", str(args)])
    else:
        self.append(str(args))

print("    Patch appliqué : int et float enregistrés.")

# ── 2. Détermination du tag BentoML ─────────────────────────────────────────
import bentoml  # noqa: E402

if len(sys.argv) > 1:
    bento_tag = sys.argv[1]
else:
    # Auto-détecter le tag latest
    try:
        bentos = bentoml.list("seattle_energy_prediction")
        if not bentos:
            print("ERREUR : Aucun bento 'seattle_energy_prediction' trouvé.")
            print("Lancez d'abord : bentoml build")
            sys.exit(1)
        # Prend le plus récent
        bento_tag = str(bentos[-1].tag)
        print(f"    Tag détecté automatiquement : {bento_tag}")
    except Exception as e:
        print(f"ERREUR lors de la détection du tag : {e}")
        sys.exit(1)

# ── 3. Containerize ─────────────────────────────────────────────────────────
print(f"\n>>> Containerization de : {bento_tag}")
print("    (Équivalent à : bentoml containerize " + bento_tag + ")\n")

try:
    bentoml.container.build(
        bento_tag,
        backend="docker",
    )
    print("\n>>> Image Docker créée avec succès !")
    print("    Vérifiez avec : docker images seattle_energy_prediction")
except Exception as e:
    print(f"\nERREUR lors de la containerization : {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
