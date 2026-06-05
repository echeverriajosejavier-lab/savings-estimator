"""
Demo interactivo de carga de historial — Jul 2024 a Dic 2024.
Las respuestas del usuario están pre-cargadas; se imprimen tal como
aparecerían en una sesión real para que el flujo sea legible.

Datos simulados:
  Ingresos fijos:      sueldo $280.000 + honorarios $15.000 (× 6 meses)
  Ingreso adicional:   freelance $90.000 en Oct
  Gastos fijos:        alquiler $130.000 + servicios $21.000 +
                       alimentación $46.000 + transporte $13.000 (× 6 meses)
  Gastos adicionales:  salud $18.000 (Ago) · ropa $24.000 (Nov)
  Deudas:              Celular en cuotas $8.000 (Jul24–Jun25)
                       Electrodomésticos $12.000 (Abr24–Mar25)
  Tarjeta:             Jul 15k · Ago 22k · Sep 18k · Oct 25k · Nov 30k · Dic 42k
  Ahorro manual:       4 de 6 meses anotados
"""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

from db.connection import SessionLocal
from services.history import HistoryLoader
from services.savings import SavingsService

# ── Cola de respuestas simuladas ─────────────────────────────────────────
#    Cada elemento = lo que el usuario tipearía en ese prompt.

DEMO_INPUTS = [
    # ── Selección de categorías
    "todo",

    # ── Ingresos fijos: sueldo
    "sueldo", "280000", "07/2024", "12/2024",
    "s",      # ¿otro ingreso fijo?

    # ── Ingresos fijos: honorarios
    "honorarios", "15000", "07/2024", "12/2024",
    "n",      # no más ingresos fijos

    # ── Ingresos adicionales
    "freelance", "90000", "10/2024",
    "",       # terminar adicionales

    # ── Gastos fijos: alquiler
    "alquiler", "130000", "07/2024", "12/2024",
    "s",      # ¿otro gasto fijo?

    # ── Gastos fijos: servicios
    "servicios", "21000", "07/2024", "12/2024",
    "s",

    # ── Gastos fijos: alimentacion
    "alimentacion", "46000", "07/2024", "12/2024",
    "s",

    # ── Gastos fijos: transporte
    "transporte", "13000", "07/2024", "12/2024",
    "n",      # no más gastos fijos

    # ── Gastos adicionales
    "salud", "18000", "08/2024",
    "ropa",  "24000", "11/2024",
    "",       # terminar adicionales

    # ── Deudas
    "Celular en cuotas", "8000",  "07/2024", "06/2025",
    "Electrodomesticos", "12000", "04/2024", "03/2025",
    "",       # terminar deudas

    # ── Tarjeta: período y montos por mes
    "07/2024", "12/2024",
    "15000",   # Jul
    "22000",   # Ago
    "18000",   # Sep
    "25000",   # Oct
    "30000",   # Nov
    "42000",   # Dic

    # ── Ahorro manual: período
    "07/2024", "12/2024",
    #  Jul: tiene registro
    "s", "52000",
    #  Ago: tiene registro
    "s", "22000",
    #  Sep: sin dato
    "n",
    #  Oct: tiene registro
    "s", "127000",
    #  Nov: sin dato
    "n",
    #  Dic: tiene registro
    "s", "26000",
]

_queue = iter(DEMO_INPUTS)


def simulated_input(prompt: str = "") -> str:
    val = next(_queue)
    display = val if val else "(vacío)"
    print(f"{prompt}{display}")
    return val


# ── Ejecutar demo ─────────────────────────────────────────────────────────
with SessionLocal() as session:
    try:
        loader  = HistoryLoader(session, input_fn=simulated_input)
        summary = loader.run()
        session.commit()

        # ── Resumen de carga ───────────────────────────────────────────────
        summary.print_report()

        # ── Monthly summary de los meses cargados ─────────────────────────
        print()
        print("─" * 82)
        svc     = SavingsService(session)
        records = [r for r in svc.get_all() if r.year == 2024]

        if records:
            print(f"{'Período':<16} {'Ingresos':>11} {'G.Fijos':>10} "
                  f"{'G.Adic.':>9} {'Deudas':>9} {'Tarjeta':>9} {'Ahorro':>11}")
            print("─" * 86)
            for r in records:
                marker = " ✗" if float(r.savings) < 0 else ""
                print(
                    f"{r.period:<16} "
                    f"${float(r.total_income):>10,.0f} "
                    f"${float(r.fixed_expenses):>9,.0f} "
                    f"${float(r.additional_expenses):>8,.0f} "
                    f"${float(r.debt_payments):>8,.0f} "
                    f"${float(r.credit_card):>8,.0f} "
                    f"${float(r.savings):>10,.0f}{marker}"
                )

    except Exception:
        session.rollback()
        raise
