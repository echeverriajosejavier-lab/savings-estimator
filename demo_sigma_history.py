"""Demo: evolución histórica de σ_pred mes a mes."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
from db.connection import SessionLocal
from services.savings     import SavingsService
from services.reliability import sigma_pred_history, print_sigma_history

# ── 1. Datos reales de la DB ──────────────────────────────────────────────────
print("\n" + "=" * 50)
print("  Datos reales (DB)")
print("=" * 50)

with SessionLocal() as session:
    records = SavingsService(session).get_all()

if records:
    series_db     = [float(r.savings) for r in records]
    labels_db     = [(r.year, r.month) for r in records]
    points_db     = sigma_pred_history(series_db, labels_db)
    print_sigma_history(points_db)
else:
    print("  (sin datos en la base — ejecuta seed.py primero)")

# ── 2. Serie sintética 30 meses — muestra las tres categorías ────────────────
print("\n" + "=" * 50)
print("  Serie sintética — 30 meses")
print("=" * 50)

rng         = np.random.default_rng(42)
series_syn  = rng.normal(loc=80_000, scale=25_000, size=30).tolist()

# Etiquetas: Ene 2024 → Jun 2026
labels_syn: list[tuple[int, int]] = []
year, month = 2024, 1
for _ in range(30):
    labels_syn.append((year, month))
    month += 1
    if month > 12:
        month = 1
        year += 1

points_syn = sigma_pred_history(series_syn, labels_syn)
print_sigma_history(points_syn)

print()
print("  Clasificación:")
print("    < 6 meses  → (insuficiente)")
print("    6–23 meses → ⚠️  en desarrollo")
print("    24+ meses  → ✅ confiable")
print()
