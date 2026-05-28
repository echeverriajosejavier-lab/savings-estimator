"""Datos de ejemplo: 3 meses con ingresos variables y gastos."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from db.connection import SessionLocal
from db.models import Month, Income, Expense
from db.models.expense import ExpenseType

months_data = [
    # (year, month, notes)
    (2025, 3, "Marzo — mes con proyecto freelance extra"),
    (2025, 4, "Abril — solo sueldo base"),
    (2025, 5, "Mayo — sueldo + bono trimestral"),
]

incomes_data = [
    # (month_idx, source, amount, description)
    (0, "sueldo",    250_000, "Sueldo marzo"),
    (0, "freelance", 80_000,  "Proyecto web cliente A"),
    (1, "sueldo",    250_000, "Sueldo abril"),
    (2, "sueldo",    250_000, "Sueldo mayo"),
    (2, "bono",      75_000,  "Bono Q1"),
]

expenses_data = [
    # (month_idx, category, description, amount, type, is_recurring)
    # --- Gastos fijos ---
    (0, "alquiler",   "Alquiler depto",     120_000, ExpenseType.fixed, True),
    (0, "servicios",  "Luz + gas + internet", 18_000, ExpenseType.fixed, True),
    (0, "alimentacion","Supermercado mes",    45_000, ExpenseType.fixed, True),
    (0, "transporte", "SUBE + nafta",         12_000, ExpenseType.fixed, True),
    # --- Gastos adicionales marzo ---
    (0, "salud",      "Dentista",             15_000, ExpenseType.additional, False),
    (0, "ocio",       "Salida cumpleaños",     8_000, ExpenseType.additional, False),

    # --- Gastos fijos abril ---
    (1, "alquiler",   "Alquiler depto",     120_000, ExpenseType.fixed, True),
    (1, "servicios",  "Luz + gas + internet", 18_000, ExpenseType.fixed, True),
    (1, "alimentacion","Supermercado mes",    48_000, ExpenseType.fixed, True),
    (1, "transporte", "SUBE + nafta",         12_000, ExpenseType.fixed, True),
    # --- Gastos adicionales abril ---
    (1, "ropa",       "Compra temporada",     22_000, ExpenseType.additional, False),
    (1, "electronica","Teclado nuevo",        35_000, ExpenseType.additional, False),

    # --- Gastos fijos mayo ---
    (2, "alquiler",   "Alquiler depto",     120_000, ExpenseType.fixed, True),
    (2, "servicios",  "Luz + gas + internet", 20_000, ExpenseType.fixed, True),
    (2, "alimentacion","Supermercado mes",    47_000, ExpenseType.fixed, True),
    (2, "transporte", "SUBE + nafta",         12_000, ExpenseType.fixed, True),
    # --- Gastos adicionales mayo ---
    (2, "viaje",      "Escapada fin de semana", 30_000, ExpenseType.additional, False),
]

with SessionLocal() as session:
    # Crear meses
    month_objs = []
    for year, month, notes in months_data:
        m = Month(year=year, month=month, notes=notes)
        session.add(m)
        month_objs.append(m)
    session.flush()  # obtiene los IDs

    # Crear ingresos
    for idx, source, amount, desc in incomes_data:
        session.add(Income(
            month_id=month_objs[idx].id,
            source=source,
            amount=amount,
            description=desc,
        ))

    # Crear gastos
    for idx, cat, desc, amount, etype, recurring in expenses_data:
        session.add(Expense(
            month_id=month_objs[idx].id,
            category=cat,
            description=desc,
            amount=amount,
            expense_type=etype,
            is_recurring=recurring,
        ))

    session.commit()
    print("Datos de ejemplo insertados correctamente.")
