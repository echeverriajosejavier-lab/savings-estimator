"""Servicio de ahorro histórico: lee monthly_summary y expone la serie temporal."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass
class MonthlySavings:
    year: int
    month: int
    period: str
    total_income: Decimal
    fixed_expenses: Decimal
    additional_expenses: Decimal
    total_expenses: Decimal
    debt_payments: Decimal
    credit_card: Decimal
    savings: Decimal

    @property
    def date(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def savings_pct(self) -> float:
        if self.total_income == 0:
            return 0.0
        return round(float(self.savings / self.total_income * 100), 2)

    @property
    def is_positive(self) -> bool:
        return self.savings > 0


class SavingsService:
    _QUERY = """
        SELECT year, month, periodo,
               total_ingresos, gastos_fijos,
               gastos_adicionales, total_gastos,
               total_deudas, total_tarjeta, ahorro
        FROM monthly_summary
    """

    def __init__(self, session: Session):
        self._session = session

    # ------------------------------------------------------------------
    # Lecturas
    # ------------------------------------------------------------------

    def get_all(self) -> list[MonthlySavings]:
        """Toda la historia, ordenada de más antiguo a más reciente."""
        rows = self._session.execute(
            text(self._QUERY + " ORDER BY year, month")
        ).fetchall()
        return [self._to_record(r) for r in rows]

    def get_range(
        self,
        from_year: int, from_month: int,
        to_year: int,   to_month: int,
    ) -> list[MonthlySavings]:
        """Registros dentro de un rango de fechas (extremos incluidos)."""
        rows = self._session.execute(
            text(
                self._QUERY
                + " WHERE (year > :fy OR (year = :fy AND month >= :fm))"
                + "   AND (year < :ty OR (year = :ty AND month <= :tm))"
                + " ORDER BY year, month"
            ),
            {"fy": from_year, "fm": from_month, "ty": to_year, "tm": to_month},
        ).fetchall()
        return [self._to_record(r) for r in rows]

    # ------------------------------------------------------------------
    # Serie temporal
    # ------------------------------------------------------------------

    def get_savings_series(self) -> list[float]:
        """Ahorro de cada mes como lista de floats (para métricas y proyecciones)."""
        return [float(r.savings) for r in self.get_all()]

    def get_income_series(self) -> list[float]:
        return [float(r.total_income) for r in self.get_all()]

    def get_expense_series(self) -> list[float]:
        return [float(r.total_expenses) for r in self.get_all()]

    # ------------------------------------------------------------------
    # Agregados rápidos
    # ------------------------------------------------------------------

    def summary_stats(self) -> dict:
        records = self.get_all()
        if not records:
            return {}
        savings = [float(r.savings) for r in records]
        incomes = [float(r.total_income) for r in records]
        positive_months = sum(1 for s in savings if s > 0)
        return {
            "n_months": len(records),
            "avg_savings": sum(savings) / len(savings),
            "min_savings": min(savings),
            "max_savings": max(savings),
            "avg_income": sum(incomes) / len(incomes),
            "positive_months": positive_months,
            "pct_positive_months": round(positive_months / len(records) * 100, 1),
        }

    # ------------------------------------------------------------------

    @staticmethod
    def _to_record(row) -> MonthlySavings:
        return MonthlySavings(
            year=row.year,
            month=row.month,
            period=row.periodo,
            total_income=row.total_ingresos,
            fixed_expenses=row.gastos_fijos,
            additional_expenses=row.gastos_adicionales,
            total_expenses=row.total_gastos,
            debt_payments=row.total_deudas,
            credit_card=row.total_tarjeta,
            savings=row.ahorro,
        )
