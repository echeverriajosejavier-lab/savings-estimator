"""Demo saldo acumulado y metas — datos de prueba con rollback."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from datetime import date
from db.connection import SessionLocal
from services.balance import BalanceService

with SessionLocal() as session:
    try:
        svc = BalanceService(session)

        # Configurar saldo inicial y meta de prueba
        svc.set_initial_balance(500_000)
        svc.set_goal(
            name="Vacaciones",
            target_amount=1_000_000,
            deadline=date(2026, 12, 1),
        )
        session.flush()

        # ── Saldo ─────────────────────────────────────────────────────
        balance = svc.get_total_balance()
        balance.print_report()

        # ── Meta ──────────────────────────────────────────────────────
        progress = svc.goal_progress()
        progress.print_report()

    finally:
        session.rollback()
