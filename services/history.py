"""
Carga interactiva de historial financiero mes a mes.

Uso básico:
    with SessionLocal() as session:
        loader = HistoryLoader(session)
        summary = loader.run()
        summary.print_report()
        session.commit()

Para pruebas / demos inyectá input_fn y print_fn.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Callable

from sqlalchemy import text
from sqlalchemy.orm import Session

from db.models.month import Month
from db.models.income import Income
from db.models.expense import Expense, ExpenseType
from db.models.debt import CreditCardExpense
from db.models.manual_savings import ManualSavingsRecord
from services.debt import DebtService

# ── Utilidades internas ───────────────────────────────────────────────────

MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
         "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


def _label(year: int, month: int) -> str:
    return f"{MESES[month - 1]} {year}"


def _months_in_range(start: date, end: date) -> list[tuple[int, int]]:
    result: list[tuple[int, int]] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        result.append((y, m))
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return result


def _parse_amount(raw: str) -> float:
    """Acepta: '250000', '250.000', '250,000', '$250.000'."""
    s = re.sub(r"[$\s]", "", raw.strip())
    if re.match(r"^\d{1,3}(\.\d{3})+$", s):   # separador de miles con punto
        s = s.replace(".", "")
    elif re.match(r"^\d{1,3}(,\d{3})+$", s):  # separador de miles con coma
        s = s.replace(",", "")
    else:
        s = s.replace(",", ".")                # coma decimal
    return float(s)


# ── Data classes ──────────────────────────────────────────────────────────

@dataclass
class LoadStats:
    fixed_income_months:    int = 0
    additional_incomes:     int = 0
    fixed_expense_months:   int = 0
    additional_expenses:    int = 0
    debts:                  int = 0
    credit_months:          int = 0
    manual_savings_loaded:  int = 0
    manual_savings_missing: int = 0
    months_created:         int = 0
    months_existing:        int = 0

    @property
    def total_months(self) -> int:
        return self.months_created + self.months_existing


@dataclass
class HistorySummary:
    period_start: date
    period_end:   date
    stats:        LoadStats

    def print_report(self) -> None:
        s  = self.stats
        ps = _label(self.period_start.year, self.period_start.month)
        pe = _label(self.period_end.year,   self.period_end.month)
        n  = s.total_months
        print()
        print("Historial cargado exitosamente:")
        print(f"  Período:        {ps} — {pe}  ({n} mes{'es' if n != 1 else ''})")
        if s.fixed_income_months or s.additional_incomes:
            parts = []
            if s.fixed_income_months:
                parts.append(f"{s.fixed_income_months} fijo(s)")
            if s.additional_incomes:
                parts.append(f"{s.additional_incomes} adicional(es)")
            print(f"  Ingresos:       {', '.join(parts)} cargados")
        if s.fixed_expense_months or s.additional_expenses:
            parts = []
            if s.fixed_expense_months:
                parts.append(f"{s.fixed_expense_months} mes(es) fijos")
            if s.additional_expenses:
                parts.append(f"{s.additional_expenses} adicional(es)")
            print(f"  Gastos:         {', '.join(parts)} cargados")
        if s.debts:
            print(f"  Deudas:         {s.debts} deuda(s) registrada(s)")
        if s.credit_months:
            print(f"  Tarjeta:        {s.credit_months} mes(es) cargados")
        if s.manual_savings_loaded or s.manual_savings_missing:
            miss = f" ({s.manual_savings_missing} sin dato)" if s.manual_savings_missing else ""
            print(f"  Ahorro manual:  {s.manual_savings_loaded} mes(es) registrados{miss}")


# ── Entrada interactiva ───────────────────────────────────────────────────

class _IO:
    def __init__(self, ask: Callable[[str], str], put: Callable[[str], None]):
        self._ask = ask
        self._put = put

    def required(self, prompt: str) -> str:
        while True:
            val = self._ask(prompt).strip()
            if val:
                return val
            self._put("    Campo obligatorio.")

    def optional(self, prompt: str) -> str | None:
        return self._ask(prompt).strip() or None

    def amount(self, prompt: str) -> float:
        while True:
            val = self._ask(prompt).strip()
            try:
                return _parse_amount(val)
            except ValueError:
                self._put("    Ingresá un número válido (ej: 25000 o 25.000).")

    def month_year(self, prompt: str) -> date:
        while True:
            val = self._ask(prompt).strip()
            try:
                m, y = val.split("/")
                m, y = int(m), int(y)
                if 1 <= m <= 12 and 2000 <= y <= 2100:
                    return date(y, m, 1)
            except Exception:
                pass
            self._put("    Formato: MM/AAAA  (ej: 07/2024)")

    def yes_no(self, prompt: str, default: bool | None = None) -> bool:
        hint = " (S/n)" if default is True else " (s/N)" if default is False else " (s/n)"
        while True:
            val = self._ask(f"{prompt}{hint}: ").strip().lower()
            if val in ("s", "si", "sí", "y", "yes"):
                return True
            if val in ("n", "no"):
                return False
            if val == "" and default is not None:
                return default
            self._put("    Respondé 's' o 'n'.")


# ── Categorías disponibles ────────────────────────────────────────────────

_CATEGORIES: dict[str, str] = {
    "1": "Ingresos fijos           (fuente + monto + período)",
    "2": "Ingresos adicionales     (fuente + monto + mes específico)",
    "3": "Gastos fijos             (categoría + monto + período)",
    "4": "Gastos adicionales       (categoría + monto + mes específico)",
    "5": "Deudas                   (nombre + cuota + inicio + vencimiento)",
    "6": "Tarjeta de crédito       (monto por mes dentro de un período)",
    "7": "Ahorro manual            (registro propio + comparación automática)",
}


# ── Loader principal ──────────────────────────────────────────────────────

class HistoryLoader:
    """
    Cargador interactivo de historial financiero.

    Parámetros:
        session   — sesión SQLAlchemy (no hace commit internamente)
        input_fn  — función de lectura de input (por defecto: built-in input)
        print_fn  — función de salida (por defecto: built-in print)
    """

    def __init__(
        self,
        session:  Session,
        input_fn: Callable[[str], str]   = input,
        print_fn: Callable[[str], None]  = print,
    ) -> None:
        self._s     = session
        self._io    = _IO(input_fn, print_fn)
        self._put   = print_fn
        self._stats = LoadStats()
        self._seen_months: set[tuple[int, int]] = set()

    # ── API pública ───────────────────────────────────────────────────────

    def run(self) -> HistorySummary:
        self._put("")
        self._put("=" * 54)
        self._put("  CARGA DE HISTORIAL MANUAL")
        self._put("=" * 54)

        cats = self._select_categories()

        if "1" in cats:
            self._section("INGRESOS FIJOS")
            self._load_fixed_incomes()

        if "2" in cats:
            self._section("INGRESOS ADICIONALES")
            self._load_additional_incomes()

        if "3" in cats:
            self._section("GASTOS FIJOS")
            self._load_fixed_expenses()

        if "4" in cats:
            self._section("GASTOS ADICIONALES")
            self._load_additional_expenses()

        if "5" in cats:
            self._section("DEUDAS")
            self._load_debts()

        if "6" in cats:
            self._section("TARJETA DE CRÉDITO")
            self._load_credit_card()

        if "7" in cats:
            self._section("AHORRO MANUAL")
            self._load_manual_savings()

        self._s.flush()

        sorted_ms = sorted(self._seen_months)
        if sorted_ms:
            ps = date(sorted_ms[0][0],  sorted_ms[0][1],  1)
            pe = date(sorted_ms[-1][0], sorted_ms[-1][1], 1)
        else:
            ps = pe = date.today()

        return HistorySummary(period_start=ps, period_end=pe, stats=self._stats)

    # ── Cargadores por categoría ──────────────────────────────────────────

    def _load_fixed_incomes(self) -> None:
        while True:
            source = self._io.required("  Fuente (ej: 'sueldo'): ")
            amount = self._io.amount("  Monto mensual: $")
            start  = self._io.month_year("  Mes inicio  (MM/AAAA): ")
            end    = self._io.month_year("  Mes fin     (MM/AAAA): ")
            months = _months_in_range(start, end)
            for y, m in months:
                mo = self._get_or_create_month(y, m)
                self._s.add(Income(month_id=mo.id, source=source, amount=amount,
                                   description=source))
            self._s.flush()
            self._stats.fixed_income_months += len(months)
            self._put(f"  → {len(months)} mes(es) de '{source}' a ${amount:,.0f}/mes")
            if not self._io.yes_no("  ¿Agregar otra fuente de ingreso fijo?", default=False):
                break

    def _load_additional_incomes(self) -> None:
        self._put("  (Dejá la fuente vacía para terminar.)")
        while True:
            source = self._io.optional("  Fuente: ")
            if not source:
                break
            amount = self._io.amount("  Monto: $")
            period = self._io.month_year("  Mes (MM/AAAA): ")
            mo = self._get_or_create_month(period.year, period.month)
            self._s.add(Income(month_id=mo.id, source=source, amount=amount))
            self._s.flush()
            self._stats.additional_incomes += 1
            self._put(f"  → {_label(period.year, period.month)}: {source} ${amount:,.0f}")

    def _load_fixed_expenses(self) -> None:
        while True:
            cat    = self._io.required("  Categoría (ej: 'alquiler'): ")
            amount = self._io.amount("  Monto mensual: $")
            start  = self._io.month_year("  Mes inicio  (MM/AAAA): ")
            end    = self._io.month_year("  Mes fin     (MM/AAAA): ")
            months = _months_in_range(start, end)
            for y, m in months:
                mo = self._get_or_create_month(y, m)
                self._s.add(Expense(month_id=mo.id, category=cat, amount=amount,
                                    expense_type=ExpenseType.fixed, is_recurring=True))
            self._s.flush()
            self._stats.fixed_expense_months += len(months)
            self._put(f"  → {len(months)} mes(es) de '{cat}' a ${amount:,.0f}/mes")
            if not self._io.yes_no("  ¿Agregar otro gasto fijo?", default=False):
                break

    def _load_additional_expenses(self) -> None:
        self._put("  (Dejá la categoría vacía para terminar.)")
        while True:
            cat = self._io.optional("  Categoría: ")
            if not cat:
                break
            amount = self._io.amount("  Monto: $")
            period = self._io.month_year("  Mes (MM/AAAA): ")
            mo = self._get_or_create_month(period.year, period.month)
            self._s.add(Expense(month_id=mo.id, category=cat, amount=amount,
                                expense_type=ExpenseType.additional, is_recurring=False))
            self._s.flush()
            self._stats.additional_expenses += 1
            self._put(f"  → {_label(period.year, period.month)}: {cat} ${amount:,.0f}")

    def _load_debts(self) -> None:
        self._put("  (Dejá el nombre vacío para terminar.)")
        debt_svc = DebtService(self._s)
        while True:
            name = self._io.optional("  Nombre de la deuda: ")
            if not name:
                break
            amount = self._io.amount("  Cuota mensual: $")
            start  = self._io.month_year("  Mes inicio      (MM/AAAA): ")
            end    = self._io.month_year("  Mes vencimiento (MM/AAAA): ")
            debt_svc.create(name=name, monthly_amount=amount,
                            start_date=start, end_date=end)
            self._stats.debts += 1
            self._put(
                f"  → '{name}' registrada — ${amount:,.0f}/mes  "
                f"({_label(start.year, start.month)} — {_label(end.year, end.month)})"
            )

    def _load_credit_card(self) -> None:
        start  = self._io.month_year("  Mes inicio (MM/AAAA): ")
        end    = self._io.month_year("  Mes fin    (MM/AAAA): ")
        months = _months_in_range(start, end)
        for y, m in months:
            lbl    = _label(y, m)
            amount = self._io.amount(f"  Tarjeta {lbl}: $")
            if amount <= 0:
                self._put(f"  → {lbl}: sin gasto de tarjeta")
                continue
            mo = self._get_or_create_month(y, m)
            self._s.add(CreditCardExpense(month_id=mo.id, description="Total", amount=amount))
            self._s.flush()
            self._stats.credit_months += 1
            self._put(f"  → {lbl}: ${amount:,.0f}")

    def _load_manual_savings(self) -> None:
        self._put("  Se comparará tu registro con el cálculo automático del sistema.")
        start  = self._io.month_year("  Período inicio (MM/AAAA): ")
        end    = self._io.month_year("  Período fin    (MM/AAAA): ")
        months = _months_in_range(start, end)
        for y, m in months:
            lbl = _label(y, m)
            has = self._io.yes_no(f"  ¿Tenés el ahorro anotado para {lbl}?", default=False)
            if not has:
                self._stats.manual_savings_missing += 1
                continue
            amount = self._io.amount(f"  Ahorro {lbl}: $")
            mo = self._get_or_create_month(y, m)
            existing = self._s.query(ManualSavingsRecord).filter_by(month_id=mo.id).first()
            if existing:
                self._put(f"  Ya existe un registro para {lbl}. Omitiendo.")
                self._stats.manual_savings_loaded += 1
                continue
            self._s.add(ManualSavingsRecord(month_id=mo.id, recorded_savings=amount))
            self._s.flush()
            calc = self._calculated_savings(y, m)
            if calc is not None:
                diff = amount - calc
                if abs(diff) < 1:
                    verdict = "coincide con el cálculo automático ✓"
                else:
                    sign    = "+" if diff >= 0 else ""
                    verdict = f"Tu registro manual difiere ${sign}{diff:,.0f} del cálculo automático"
                self._put(f"    Calculado: ${calc:,.0f} | {verdict}")
            self._stats.manual_savings_loaded += 1

    # ── Internos ──────────────────────────────────────────────────────────

    def _select_categories(self) -> set[str]:
        self._put("")
        self._put("Categorías disponibles:")
        for k, v in _CATEGORIES.items():
            self._put(f"  {k} — {v}")
        self._put("")
        raw = self._io.required('→ Elegí qué cargar (ej: "1 3 5" o "todo"): ')
        if raw.strip().lower() in ("todo", "all", "todos"):
            return set(_CATEGORIES)
        selected = {t for t in re.findall(r"\d", raw) if t in _CATEGORIES}
        if not selected:
            self._put("  Sin selección válida. Cargando todo.")
            return set(_CATEGORIES)
        names = [_CATEGORIES[k].split("(")[0].strip() for k in sorted(selected)]
        self._put(f"  Cargando: {', '.join(names)}")
        return selected

    def _section(self, title: str) -> None:
        self._put("")
        self._put(f"── {title} {'─' * max(0, 42 - len(title))}")

    def _get_or_create_month(self, year: int, month: int) -> Month:
        existing = (
            self._s.query(Month)
            .filter(Month.year == year, Month.month == month)
            .first()
        )
        if existing:
            if (year, month) not in self._seen_months:
                self._stats.months_existing += 1
                self._seen_months.add((year, month))
            return existing
        mo = Month(year=year, month=month)
        self._s.add(mo)
        self._s.flush()
        if (year, month) not in self._seen_months:
            self._stats.months_created += 1
            self._seen_months.add((year, month))
        return mo

    def _calculated_savings(self, year: int, month: int) -> float | None:
        row = self._s.execute(
            text("SELECT ahorro FROM monthly_summary WHERE year = :y AND month = :m"),
            {"y": year, "m": month},
        ).fetchone()
        return float(row.ahorro) if row else None
