"""Ejemplo interactivo - que devuelve cada metodo de SavingsService."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from db.connection import SessionLocal
from services.savings import SavingsService

with SessionLocal() as session:
    svc = SavingsService(session)

    # ── get_all() ──────────────────────────────────────────────────────
    print("=" * 60)
    print("svc.get_all()  →  lista de MonthlySavings")
    print("=" * 60)
    records = svc.get_all()
    for r in records:
        print(f"\n  MonthlySavings(")
        print(f"    year={r.year}, month={r.month}")
        print(f"    period='{r.period}'")
        print(f"    date={r.date}")
        print(f"    total_income={float(r.total_income):,.0f}")
        print(f"    fixed_expenses={float(r.fixed_expenses):,.0f}")
        print(f"    additional_expenses={float(r.additional_expenses):,.0f}")
        print(f"    total_expenses={float(r.total_expenses):,.0f}")
        print(f"    savings={float(r.savings):,.0f}")
        print(f"    savings_pct={r.savings_pct}%")
        print(f"    is_positive={r.is_positive}")
        print(f"  )")

    # ── get_savings_series() ───────────────────────────────────────────
    print("\n" + "=" * 60)
    print("svc.get_savings_series()  →  list[float]")
    print("=" * 60)
    series = svc.get_savings_series()
    print(f"  {series}")

    # ── get_income_series() ────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("svc.get_income_series()  →  list[float]")
    print("=" * 60)
    print(f"  {svc.get_income_series()}")

    # ── get_expense_series() ───────────────────────────────────────────
    print("\n" + "=" * 60)
    print("svc.get_expense_series()  →  list[float]")
    print("=" * 60)
    print(f"  {svc.get_expense_series()}")

    # ── get_range() ────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("svc.get_range(2025, 4, 2025, 5)  →  solo abril y mayo")
    print("=" * 60)
    rng = svc.get_range(2025, 4, 2025, 5)
    for r in rng:
        print(f"  {r.period}: ahorro={float(r.savings):,.0f}  ({r.savings_pct}%)")

    # ── summary_stats() ───────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("svc.summary_stats()  →  dict")
    print("=" * 60)
    stats = svc.summary_stats()
    for k, v in stats.items():
        print(f"  '{k}': {v}")
