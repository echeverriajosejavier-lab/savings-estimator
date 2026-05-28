"""Demo Etapa 2 - serie temporal de ahorro historico."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from db.connection import SessionLocal
from services.savings import SavingsService

SEP = "-" * 78

with SessionLocal() as session:
    svc = SavingsService(session)

    # ── Tabla detallada ────────────────────────────────────────────────
    records = svc.get_all()

    print(f"\n{'RESUMEN MENSUAL':^78}")
    print(SEP)
    print(f"{'Período':<13} {'Ingresos':>12} {'G.Fijos':>12} {'G.Adicional':>12} {'Ahorro':>12} {'%Ahorro':>7}")
    print(SEP)
    for r in records:
        marker = "  (!)" if not r.is_positive else ""
        print(
            f"{r.period:<13} "
            f"{float(r.total_income):>12,.0f} "
            f"{float(r.fixed_expenses):>12,.0f} "
            f"{float(r.additional_expenses):>12,.0f} "
            f"{float(r.savings):>12,.0f} "
            f"{r.savings_pct:>6.1f}%"
            f"{marker}"
        )
    print(SEP)

    # ── Serie temporal ─────────────────────────────────────────────────
    series = svc.get_savings_series()
    print(f"\nSerie temporal de ahorros (ARS):")
    print("  " + " -> ".join(f"{v:,.0f}" for v in series))

    # ── Estadísticas rápidas ───────────────────────────────────────────
    stats = svc.summary_stats()
    print(f"\n{'ESTADÍSTICAS RÁPIDAS':^78}")
    print(SEP)
    print(f"  Meses registrados     : {stats['n_months']}")
    print(f"  Ingreso promedio      : ${stats['avg_income']:>12,.0f}")
    print(f"  Ahorro promedio       : ${stats['avg_savings']:>12,.0f}")
    print(f"  Ahorro mínimo         : ${stats['min_savings']:>12,.0f}")
    print(f"  Ahorro máximo         : ${stats['max_savings']:>12,.0f}")
    print(f"  Meses con ahorro > 0  : {stats['positive_months']}/{stats['n_months']}  ({stats['pct_positive_months']}%)")
    print(SEP)
