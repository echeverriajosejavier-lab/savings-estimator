"""
Evolución mensual por categoría — dos vistas complementarias.
Vista 1: barras apiladas con línea de ingreso y ahorro sombreado.
Vista 2: líneas por categoría, ahorro neto destacado.
"""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.ticker import FuncFormatter

from db.connection import SessionLocal
from services.savings import SavingsService

# ── Datos desde la BD ────────────────────────────────────────────────────
with SessionLocal() as session:
    records = SavingsService(session).get_all()

if not records:
    print("Sin datos. Ejecuta seed.py y seed_debts.py primero.")
    sys.exit(1)

MESES = ["Ene","Feb","Mar","Abr","May","Jun",
         "Jul","Ago","Sep","Oct","Nov","Dic"]

labels     = [f"{MESES[r.month-1]} {str(r.year)[-2:]}" for r in records]
xs         = np.arange(len(records))

incomes    = np.array([float(r.total_income)        for r in records])
fixed      = np.array([float(r.fixed_expenses)      for r in records])
additional = np.array([float(r.additional_expenses) for r in records])
debts      = np.array([float(r.debt_payments)       for r in records])
credit     = np.array([float(r.credit_card)         for r in records])
savings    = np.array([float(r.savings)             for r in records])

# Topes acumulados de cada capa apilada
b_additional = fixed
b_debts      = fixed + additional
b_credit     = fixed + additional + debts
total_spend  = fixed + additional + debts + credit   # = tope total de las barras

# ── Paleta ───────────────────────────────────────────────────────────────
C_FIXED   = "#e67e22"   # naranja  — gastos fijos
C_ADDL    = "#f1c40f"   # amarillo — gastos adicionales
C_DEBTS   = "#e74c3c"   # rojo     — deudas
C_CREDIT  = "#9b59b6"   # violeta  — tarjeta
C_INCOME  = "#2c3e50"   # azul osc — ingresos
C_SAVINGS = "#27ae60"   # verde    — ahorro neto
C_POS     = "#2ecc71"   # verde cl — zona positiva
C_NEG     = "#e74c3c"   # rojo     — zona déficit

def ars(x, _=None):
    if abs(x) >= 1_000:
        return f"${x/1_000:.0f}k"
    return f"${x:.0f}"

fmt_ars = FuncFormatter(ars)

# ══════════════════════════════════════════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 12))
fig.suptitle("Evolución mensual por categoría", fontsize=13, fontweight="bold", y=0.99)

W = 0.62   # ancho de barra

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# VISTA 1 — Barras apiladas
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ax1.bar(xs, fixed,      width=W, color=C_FIXED,  label="Gastos fijos",       zorder=3)
ax1.bar(xs, additional, width=W, color=C_ADDL,   label="Gastos adicionales", zorder=3,
        bottom=b_additional)
ax1.bar(xs, debts,      width=W, color=C_DEBTS,  label="Deudas",             zorder=3,
        bottom=b_debts)
ax1.bar(xs, credit,     width=W, color=C_CREDIT, label="Tarjeta de crédito", zorder=3,
        bottom=b_credit)

# Zona de ahorro: espacio entre el tope de las barras y la línea de ingreso.
# Positivo → barra verde desde total_spend hasta income.
# Negativo → barra roja desde income hasta total_spend (el stack sobrepasa el ingreso).
savings_pos = np.maximum(savings, 0)          # ≥0 donde hay ahorro
savings_neg = np.abs(np.minimum(savings, 0))  # >0 donde hay déficit

ax1.bar(xs, savings_pos, width=W, color=C_POS, alpha=0.55,
        bottom=total_spend, label="Ahorro positivo", zorder=4)
ax1.bar(xs, savings_neg, width=W, color=C_NEG, alpha=0.40,
        bottom=incomes,    label="Déficit",          zorder=4)

# Línea de ingreso total
ax1.plot(xs, incomes, color=C_INCOME, linewidth=2.2, marker="o", markersize=8,
         zorder=5, label="Ingreso total", clip_on=False)

# Etiqueta del ahorro neto sobre cada barra
for i, s in enumerate(savings):
    is_pos  = s >= 0
    y_ref   = float(incomes[i]) if is_pos else float(total_spend[i])
    color   = C_SAVINGS if is_pos else C_NEG
    sign    = "+" if is_pos else ""
    ax1.annotate(
        f"{sign}{ars(s)}",
        xy=(i, y_ref + 3_000),
        ha="center", va="bottom", fontsize=9, color=color, fontweight="bold", zorder=6,
    )

ax1.set_xticks(xs)
ax1.set_xticklabels(labels, fontsize=9.5)
ax1.yaxis.set_major_formatter(fmt_ars)
ax1.set_title("Barras apiladas — composición de gastos vs. ingreso", fontsize=10.5, pad=8)
ax1.set_ylabel("ARS")
ax1.legend(fontsize=8.5, loc="upper right", ncol=2, framealpha=0.9)
ax1.grid(axis="y", alpha=0.25, zorder=0)
ax1.spines[["top", "right"]].set_visible(False)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# VISTA 2 — Líneas por categoría
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# (nombre, datos, color, grosor, marcador, estilo_línea)
_lines = [
    ("Ingreso total",       incomes,    C_INCOME,  2.0, "o", "--"),
    ("Gastos fijos",        fixed,      C_FIXED,   1.8, "s", "-" ),
    ("Gastos adicionales",  additional, C_ADDL,    1.8, "^", "-" ),
    ("Deudas",              debts,      C_DEBTS,   1.8, "D", "-" ),
    ("Tarjeta de crédito",  credit,     C_CREDIT,  1.8, "P", "-" ),
    ("Ahorro neto",         savings,    C_SAVINGS, 3.2, "o", "-" ),
]

for name, series, color, lw, marker, ls in _lines:
    ax2.plot(xs, series, color=color, linewidth=lw, marker=marker,
             markersize=6 if name != "Ahorro neto" else 8,
             linestyle=ls, zorder=4, label=name)

ax2.axhline(0, color="black", linewidth=0.9, zorder=2)

# Sombra bajo el ahorro neto
ax2.fill_between(xs, savings, 0,
                 where=(savings >= 0), alpha=0.15, color=C_POS,
                 interpolate=True, zorder=1)
ax2.fill_between(xs, savings, 0,
                 where=(savings < 0),  alpha=0.15, color=C_NEG,
                 interpolate=True, zorder=1)

ax2.set_xticks(xs)
ax2.set_xticklabels(labels, fontsize=9.5)
ax2.yaxis.set_major_formatter(fmt_ars)
ax2.set_title("Líneas — evolución de cada categoría en el tiempo", fontsize=10.5, pad=8)
ax2.set_ylabel("ARS")
ax2.legend(fontsize=8.5, loc="upper right", ncol=2, framealpha=0.9)
ax2.grid(axis="y", alpha=0.25, zorder=0)
ax2.spines[["top", "right"]].set_visible(False)

# ── Mostrar ───────────────────────────────────────────────────────────────
plt.tight_layout(rect=[0, 0, 1, 0.98])
plt.show()
