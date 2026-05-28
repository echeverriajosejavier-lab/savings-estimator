"""Demo Etapa 4 — proyeccion 6 meses con datos de la DB."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from db.connection import SessionLocal
from services.savings    import SavingsService
from services.projection import ProjectionService

HORIZON = 6

with SessionLocal() as session:
    records = SavingsService(session).get_all()

series      = [float(r.savings) for r in records]
start_year  = records[0].year
start_month = records[0].month

svc    = ProjectionService(series, start_year, start_month)
result = svc.project(HORIZON)
q      = result.quality

# ── Tabla ──────────────────────────────────────────────────────────────
sep_h = "+" + "-"*10 + "+" + "-"*12 + "+" + "-"*12 + "+" + "-"*12 + "+" + "-"*12 + "+" + "-"*12 + "+" + "-"*12 + "+"
sep_t = "+" + "="*10 + "+" + "="*12 + "+" + "="*12 + "+" + "="*12 + "+" + "="*12 + "+" + "="*12 + "+" + "="*12 + "+"

def fmt(v):
    if v is None:
        return f"{'—':>10}"
    return f"${v:>9,.0f}"

def fmt_sigma(v):
    if v is None:
        return f"{'—':>10}"
    return f"±{v:>9,.0f}"

print()
print("  Proyeccion de ahorro — historial + 6 meses")
print(sep_h)
print(f"| {'Periodo':<8} | {'Real':>10} | {'Tendencia':>10} | {'P10 (-)':>10} | {'P50':>10} | {'P90 (+)':>10} | {'± σ':>10} |")
print(sep_t)

prev_hist = True
for p in result.points:
    if prev_hist and not p.is_historical:
        print(sep_t)
    prev_hist = p.is_historical
    print(f"| {p.label:<8} | {fmt(p.actual)} | {fmt(p.trend)} | {fmt(p.p10)} | {fmt(p.p50)} | {fmt(p.p90)} | {fmt_sigma(p.sigma_pred)} |")

print(sep_h)

# ── Calidad de la tendencia ────────────────────────────────────────────
model = "EMPIRICO" if len(series) >= 24 else "PARAMETRICO"
print()
print(f"  [{q.icon}] {q.label}")
print(f"       {q.message}")
print(f"       Pendiente: ${q.slope:+,.0f}/mes   σ residuos: ${q.sigma_res:,.0f}   Modelo: {model} ({q.n} meses)")

# ── Diferencia Tendencia vs P50 ────────────────────────────────────────
diffs = [abs(p.p50 - p.trend) for p in result.projected]
print(f"       Diferencia promedio Tendencia vs P50: ${sum(diffs)/len(diffs):,.0f}")
