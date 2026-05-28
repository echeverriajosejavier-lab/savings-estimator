"""Demo consulta de ahorro acumulado — 8 meses con datos de la DB."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
from scipy import stats as sp
from services.projection import ProjectionService, ask_cumulative

HORIZON = 8

# Misma serie del demo_graficos.py: 32 meses, baja volatilidad
np.random.seed(7)
series = sp.norm.rvs(loc=60_000, scale=7_000, size=32).tolist()

svc = ProjectionService(series, 2022, 6)

# ── Tabla completa para 8 meses ────────────────────────────────────────
result = svc.project_cumulative(HORIZON)
result.print_table()

# ── Consulta a un nivel de confianza especifico ────────────────────────
for conf in (0.90, 0.50, 0.10):
    val = result.at_confidence(conf)
    print(f"  Con {conf:.0%} de confianza:  al menos ${val:>12,.0f}")

print()
print(f"  Tendencia deterministica ({HORIZON} meses): ${result.trend_total:,.0f}")
print(f"  (suma de las tendencias lineales mes a mes, sin ruido)")
print()

# ── Consulta interactiva ───────────────────────────────────────────────
print("  ─" * 24)
continuar = input("  ¿Probar consulta interactiva? [s/N]: ").strip().lower()
if continuar == "s":
    ask_cumulative(svc)
