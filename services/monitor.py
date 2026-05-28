"""Monitor intramensual — proyeccion al cierre del mes en curso."""
from dataclasses import dataclass
from datetime import date
import calendar
import numpy as np
from sqlalchemy.orm import Session

from db.models.month import Month
from db.models.income import Income
from db.models.expense import Expense, ExpenseType
from services.savings import MonthlySavings


# ── Umbral para "en linea": diferencia menor al 8% del promedio historico
_INLINE_PCT = 0.08
_INLINE_MIN = 3_000   # siempre mostrar diferencias mayores a este monto


@dataclass
class ComponentStatus:
    name: str
    projected: float       # valor extrapolado al cierre del mes
    historical_avg: float  # promedio de los meses previos

    @property
    def diff(self) -> float:
        return self.projected - self.historical_avg

    @property
    def message(self) -> str:
        threshold = max(abs(self.historical_avg) * _INLINE_PCT, _INLINE_MIN)
        if abs(self.diff) < threshold:
            return "en linea con lo esperado"
        direction = "por encima" if self.diff > 0 else "por debajo"
        return f"${abs(self.diff):,.0f} {direction} del promedio historico"


@dataclass
class MonitorResult:
    today:         date
    day_of_month:  int
    days_in_month: int

    # Valores extrapolados al cierre
    projected_income:     float
    projected_fixed:      float
    projected_additional: float
    projected_saving:     float

    # Referencia historica
    historical_mean: float
    historical_std:  float

    # Desviacion
    sigma_distance: float   # (proyectado - media) / std  (negativo = por debajo)

    components: list[ComponentStatus]

    @property
    def diff_from_trend(self) -> float:
        return self.projected_saving - self.historical_mean

    @property
    def status_icon(self) -> str:
        d = abs(self.sigma_distance)
        if d < 1.0:
            return "✅"
        if d < 2.0:
            return "⚠️"
        return "🚨"

    @property
    def status_label(self) -> str:
        d = abs(self.sigma_distance)
        if d < 1.0:
            return "Normal"
        if d < 2.0:
            return "Atencion"
        return "Alerta"

    def print_report(self) -> None:
        MESES = ["Enero","Febrero","Marzo","Abril","Mayo","Junio",
                 "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]
        mes   = MESES[self.today.month - 1]
        titulo = f"Monitor — {self.today.day} de {mes} {self.today.year}  (dia {self.day_of_month} de {self.days_in_month})"
        sep    = "─" * len(titulo)

        diff   = self.diff_from_trend
        sign   = "+" if diff >= 0 else "-"
        dir_s  = "por encima" if diff >= 0 else "por debajo"

        print()
        print(titulo)
        print(sep)
        print(f"  Ahorro proyectado al cierre:  ${self.projected_saving:>12,.0f}")
        print(f"  Tendencia historica:          ${self.historical_mean:>12,.0f}")
        print(f"  Diferencia:            {sign}${abs(diff):>11,.0f}  "
              f"{self.status_icon} {abs(self.sigma_distance):.1f}σ {dir_s}  [{self.status_label}]")
        print()
        print("  Desglose:")
        for c in self.components:
            print(f"  → {c.name:<22} {c.message}")
        print()


class MonitorService:
    def __init__(self, session: Session, today: date | None = None):
        self._session = session
        self._today   = today or date.today()

    def compute(self, history: list[MonthlySavings]) -> MonitorResult:
        """
        history : meses historicos cerrados (excluye el mes en curso).
                  Se usa para calcular las referencias de media y σ.
        """
        if not history:
            raise ValueError("Se necesita al menos un mes de historial para el monitor.")

        today         = self._today
        year, month   = today.year, today.month
        day           = today.day
        days_in_month = calendar.monthrange(year, month)[1]

        # ── Registro del mes actual en la DB ──────────────────────────
        month_row = (
            self._session.query(Month)
            .filter_by(year=year, month=month)
            .first()
        )

        # ── Acumulados hasta hoy ──────────────────────────────────────
        def _sum(records) -> float:
            return sum(float(r.amount) for r in records)

        if month_row:
            inc_records = (
                self._session.query(Income)
                .filter(Income.month_id == month_row.id,
                        Income.entry_date <= today)
                .all()
            )
            fix_records = (
                self._session.query(Expense)
                .filter(Expense.month_id == month_row.id,
                        Expense.expense_type == ExpenseType.fixed,
                        Expense.entry_date <= today)
                .all()
            )
            add_records = (
                self._session.query(Expense)
                .filter(Expense.month_id == month_row.id,
                        Expense.expense_type == ExpenseType.additional,
                        Expense.entry_date <= today)
                .all()
            )
        else:
            inc_records = fix_records = add_records = []

        income_so_far     = _sum(inc_records)
        fixed_so_far      = _sum(fix_records)
        additional_so_far = _sum(add_records)

        # ── Extrapolacion al cierre (ritmo diario × dias totales) ─────
        def _project(total: float) -> float:
            return (total / day) * days_in_month if day > 0 else 0.0

        projected_income     = _project(income_so_far)
        projected_fixed      = _project(fixed_so_far)
        projected_additional = _project(additional_so_far)
        projected_saving     = projected_income - projected_fixed - projected_additional

        # ── Baselines historicas ──────────────────────────────────────
        hist_savings    = [float(r.savings)              for r in history]
        hist_incomes    = [float(r.total_income)         for r in history]
        hist_fixed      = [float(r.fixed_expenses)       for r in history]
        hist_additional = [float(r.additional_expenses)  for r in history]

        historical_mean = float(np.mean(hist_savings))
        historical_std  = float(np.std(hist_savings, ddof=1)) if len(hist_savings) > 1 else float(np.std(hist_savings))

        if historical_std == 0:
            sigma_distance = 0.0
        else:
            sigma_distance = (projected_saving - historical_mean) / historical_std

        avg_income     = float(np.mean(hist_incomes))
        avg_fixed      = float(np.mean(hist_fixed))
        avg_additional = float(np.mean(hist_additional))

        components = [
            ComponentStatus("Ingresos",           projected_income,     avg_income),
            ComponentStatus("Gastos fijos",        projected_fixed,      avg_fixed),
            ComponentStatus("Gastos adicionales",  projected_additional, avg_additional),
        ]

        return MonitorResult(
            today=today,
            day_of_month=day,
            days_in_month=days_in_month,
            projected_income=projected_income,
            projected_fixed=projected_fixed,
            projected_additional=projected_additional,
            projected_saving=projected_saving,
            historical_mean=historical_mean,
            historical_std=historical_std,
            sigma_distance=sigma_distance,
            components=components,
        )
