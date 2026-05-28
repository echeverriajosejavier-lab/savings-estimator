"""Demo Monitor intramensual — datos de prueba con rollback al final."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from datetime import date
from db.connection import SessionLocal
from db.models.month   import Month
from db.models.income  import Income
from db.models.expense import Expense, ExpenseType
from services.savings  import SavingsService
from services.monitor  import MonitorService

TODAY = date(2026, 5, 27)   # simula "hoy"

# ── Escenario de prueba: Mayo 2026, dia 27 de 31 ──────────────────────
# Ingresos cargados: sueldo el dia 5, bono el dia 20
# Gastos fijos:      alquiler dia 1, servicios dia 3
# Gastos adicionales: dentista dia 8, ropa dia 22, salida dia 25
# Resultado: mes de alto gasto adicional → deberia quedar por debajo del historico

CURRENT_YEAR, CURRENT_MONTH = 2026, 5

TEST_INCOMES = [
    dict(source="sueldo",    amount=270_000, entry_date=date(2026, 5,  5)),
    dict(source="freelance", amount= 40_000, entry_date=date(2026, 5, 20)),
]

TEST_FIXED = [
    dict(category="alquiler",  amount=130_000, entry_date=date(2026, 5, 1)),
    dict(category="servicios", amount= 22_000, entry_date=date(2026, 5, 3)),
]

TEST_ADDITIONAL = [
    dict(category="dentista", amount=35_000, entry_date=date(2026, 5,  8)),
    dict(category="ropa",     amount=22_000, entry_date=date(2026, 5, 22)),
    dict(category="salida",   amount=12_000, entry_date=date(2026, 5, 25)),
]

with SessionLocal() as session:
    try:
        # ── Historial cerrado (meses anteriores al actual) ─────────────
        history = SavingsService(session).get_all()

        # ── Insertar mes en curso con datos de prueba (sin commit) ─────
        month_row = Month(year=CURRENT_YEAR, month=CURRENT_MONTH)
        session.add(month_row)
        session.flush()   # obtener month_row.id sin commitear

        for d in TEST_INCOMES:
            session.add(Income(month_id=month_row.id, **d))
        for d in TEST_FIXED:
            session.add(Expense(month_id=month_row.id, expense_type=ExpenseType.fixed,    is_recurring=True,  **d))
        for d in TEST_ADDITIONAL:
            session.add(Expense(month_id=month_row.id, expense_type=ExpenseType.additional, is_recurring=False, **d))

        session.flush()   # datos visibles dentro de la sesion

        # ── Ejecutar monitor ───────────────────────────────────────────
        monitor = MonitorService(session, today=TODAY)
        result  = monitor.compute(history)

        # ── Mostrar reporte ────────────────────────────────────────────
        result.print_report()

        # ── Detalle de lo cargado este mes ────────────────────────────
        print(f"  [Datos cargados hasta el dia {TODAY.day}]")
        print(f"  Ingresos:           ${sum(d['amount'] for d in TEST_INCOMES):>10,.0f}")
        print(f"  Gastos fijos:       ${sum(d['amount'] for d in TEST_FIXED):>10,.0f}")
        print(f"  Gastos adicionales: ${sum(d['amount'] for d in TEST_ADDITIONAL):>10,.0f}")
        print()
        print(f"  σ historico:        ${result.historical_std:>10,.0f}")
        print(f"  Media historica:    ${result.historical_mean:>10,.0f}")

    finally:
        session.rollback()   # descartar datos de prueba — la DB queda intacta
