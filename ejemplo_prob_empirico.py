"""Ejemplo: probabilidad de ahorrar X usando el modelo empirico (24 meses)."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from scipy import stats as sp
from services.reliability import ReliabilityService

# Generamos datos claramente no-gaussianos (skewnorm a=10)
series_24 = sp.skewnorm.rvs(a=10, loc=5_000, scale=75_000, size=24).tolist()

svc    = ReliabilityService(series_24)
report = svc.compute()

print(f"Distribucion ajustada : {report.distribution_name}")
print(f"Media                 : ${report.mean:,.0f}")
print(f"effective_scale       : ${report.effective_scale:,.0f}")
print()

objetivos = [0, 20_000, 40_000, 60_000, 80_000, 100_000, 130_000]
print(f"{'Objetivo':>12}   {'P(ahorro >= obj)':>18}")
print("-" * 35)
for t in objetivos:
    p = report.prob_reaching(t)
    print(f"  ${t:>10,.0f}   {p*100:>6.1f}%")

print()
print("prob_around — P(ahorro ≈ objetivo) con margen automatico +/-1 desvio estandar:")
target = 60_000
p_around, low, high = report.prob_around(target)
print(f"  Probabilidad de ahorrar entre ${low:,.0f} y ${high:,.0f}")
print(f"  P(ahorro ≈ ${target:,.0f}) = {p_around*100:.1f}%")
