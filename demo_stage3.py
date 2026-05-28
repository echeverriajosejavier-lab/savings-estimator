"""Demo Etapa 3 - paso a paso."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from db.connection import SessionLocal
from services.savings import SavingsService
from services.reliability import ReliabilityService

SEP = "-" * 52

with SessionLocal() as session:
    series = SavingsService(session).get_savings_series()
    svc    = ReliabilityService(series)
    report = svc.compute()

    # ── PASO 1: estadísticas básicas ──────────────────────────────────
    print(f"\n{'PASO 1 - Estadísticas básicas':^52}")
    print(SEP)
    print(f"  Serie de ahorros : {[f'{v:,.0f}' for v in report.series]}")
    print(f"  N meses          : {report.n_months}")
    print(f"  Media            : ${report.mean:>12,.2f}")
    print(f"  Varianza         : ${report.variance:>12,.2f}")
    print(f"  Desvío estándar  : ${report.std_dev:>12,.2f}")
    print(SEP)

    # ── PASO 2: nivel del modelo ──────────────────────────────────────
    print(f"\n{'PASO 2 - Nivel del modelo':^52}")
    print(SEP)
    print(f"  Umbral mejora    : 24 meses")
    print(f"  Meses actuales   : {report.n_months}")
    print(f"  Nivel activo     : {report.model_level.value.upper()}")
    print(f"  Distribución     : {report.distribution_name}")
    if report.months_to_upgrade > 0:
        print(f"  Faltan           : {report.months_to_upgrade} meses para pasar a EMPIRICAL")
    else:
        print(f"  Modelo           : ya en nivel EMPIRICAL")
    print(SEP)

    # ── PASO 3: función de probabilidad ──────────────────────────────
    targets = [200, 400, 600, 800, 1_000]
    print(f"\n{'PASO 3 - Probabilidad de alcanzar el objetivo':^52}")
    print(SEP)
    print(f"  {'Objetivo':>12}   {'P(ahorro >= objetivo)':>22}")
    print(SEP)
    for t in targets:
        p = report.prob_reaching(t)
        bar = "#" * int(p * 20)
        print(f"  ${t:>10,.0f}   {p*100:>5.1f}%  [{bar:<20}]")
    print(SEP)
