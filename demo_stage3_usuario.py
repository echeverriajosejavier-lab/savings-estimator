"""Demo Etapa 3 — reporte de usuario: varianza alta vs varianza baja."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from scipy import stats as sp
from services.reliability import ReliabilityService, ask_probability

TARGETS = [0, 30_000, 60_000, 90_000, 120_000]

# ── Escenario A: varianza alta (12 meses, parametrico) ────────────────
# CV esperado > 100%: sueldo muy variable, gastos casi igualan ingresos
series_a = sp.norm.rvs(loc=15_000, scale=75_000, size=12).tolist()
report_a = ReliabilityService(series_a).compute()

report_a.print_report(TARGETS, period="Ene–Dic 2024 — varianza alta")

# ── Escenario B: varianza baja (24 meses, empirico) ───────────────────
# CV esperado < 30%: sueldo estable, gastos controlados
series_b = sp.skewnorm.rvs(a=3, loc=75_000, scale=20_000, size=24).tolist()
report_b = ReliabilityService(series_b).compute()

report_b.print_report(TARGETS, period="Ene 2023–Dic 2024 — varianza baja")

# ── Consulta interactiva (escenario B) ────────────────────────────────
print("\nConsulta interactiva sobre el escenario B (varianza baja):")
ask_probability(report_b)
