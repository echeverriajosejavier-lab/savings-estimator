"""Seed: dos deudas + gastos de tarjeta en los 3 meses existentes."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from datetime import date
from db.connection import SessionLocal
from db.models import Month
from services.debt import DebtService
from services.credit_card import CreditCardService
from services.balance import BalanceService
from services.savings import SavingsService

with SessionLocal() as session:
    # ── Deudas ──────────────────────────────────────────────────────────
    debt_svc = DebtService(session)

    auto = debt_svc.create(
        name="Auto",
        monthly_amount=20_000,
        start_date=date(2025, 1, 1),
        end_date=date(2026, 12, 1),
    )
    prestamo = debt_svc.create(
        name="Préstamo personal",
        monthly_amount=15_000,
        start_date=date(2025, 1, 1),
        end_date=date(2026, 6, 1),
    )
    session.flush()

    # ── Gastos de tarjeta por mes ────────────────────────────────────────
    cc_svc = CreditCardService(session)

    months = session.query(Month).order_by(Month.year, Month.month).all()
    cc_data = [
        # (mes idx, descripcion, monto)
        (0, "Nafta",              8_500),
        (0, "Farmacia",           3_200),
        (0, "Streaming (total)", 12_000),
        (1, "Restaurante",        9_800),
        (1, "Ropa online",       18_500),
        (2, "Total tarjeta",     35_000),
    ]
    for idx, desc, amount in cc_data:
        cc_svc.add(month_id=months[idx].id, description=desc, amount=amount)

    session.commit()
    print("Deudas y gastos de tarjeta insertados.\n")

# ── Reporte ──────────────────────────────────────────────────────────────
with SessionLocal() as session:
    # Monthly summary actualizado
    svc = SavingsService(session)
    records = svc.get_all()
    MESES = ["Ene","Feb","Mar","Abr","May","Jun",
             "Jul","Ago","Sep","Oct","Nov","Dic"]
    print(f"{'Período':<15} {'Ingresos':>12} {'G.Fijos':>10} "
          f"{'G.Adic.':>10} {'Deudas':>10} {'Tarjeta':>10} {'Ahorro':>12}")
    print("-" * 82)
    for r in records:
        print(f"{r.period:<15} "
              f"${float(r.total_income):>11,.0f} "
              f"${float(r.fixed_expenses):>9,.0f} "
              f"${float(r.additional_expenses):>9,.0f} "
              f"${float(r.debt_payments):>9,.0f} "
              f"${float(r.credit_card):>9,.0f} "
              f"${float(r.savings):>11,.0f}")

    print()

    # Estado de deudas
    bal = BalanceService(session)
    bal.print_debts_report()
