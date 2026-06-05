"""CRUD y métricas para deudas con cuota fija."""
from dataclasses import dataclass
from datetime import date
from sqlalchemy.orm import Session

from db.models.debt import Debt


def _months_between(start: date, end: date) -> int:
    """Cantidad de meses de start a end (inclusive, por año-mes)."""
    return max(0, (end.year - start.year) * 12 + (end.month - start.month) + 1)


def _som(d: date) -> date:
    """Primer día del mes de d."""
    return date(d.year, d.month, 1)


@dataclass
class DebtStatus:
    debt:             Debt
    total_months:     int
    paid_months:      int
    amount_paid:      float
    amount_remaining: float
    progress_pct:     float   # 0.0 – 1.0

    def print_report(self) -> None:
        MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
                 "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
        end = self.debt.end_date
        bar = _progress_bar(self.progress_pct)
        print(f"Deuda: {self.debt.name}")
        print(f"  Cuota mensual:  ${float(self.debt.monthly_amount):>12,.0f}")
        print(f"  Vencimiento:    {MESES[end.month - 1]} {end.year}")
        print(f"  Pagado:         ${self.amount_paid:>12,.0f}")
        print(f"  Restante:       ${self.amount_remaining:>12,.0f}")
        print(f"  {bar}  {self.progress_pct:.0%} cancelado")


def _progress_bar(pct: float, width: int = 15) -> str:
    filled = round(pct * width)
    return "█" * filled + "░" * (width - filled)


class DebtService:
    def __init__(self, session: Session):
        self._s = session

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def create(
        self,
        name:           str,
        monthly_amount: float,
        start_date:     date,
        end_date:       date,
        active:         bool = True,
    ) -> Debt:
        debt = Debt(
            name=name,
            monthly_amount=monthly_amount,
            start_date=start_date,
            end_date=end_date,
            active=active,
        )
        self._s.add(debt)
        self._s.flush()
        return debt

    def get(self, debt_id: int) -> Debt:
        d = self._s.get(Debt, debt_id)
        if d is None:
            raise ValueError(f"Debt id={debt_id} not found")
        return d

    def get_all(self) -> list[Debt]:
        return self._s.query(Debt).order_by(Debt.start_date).all()

    def get_active(self) -> list[Debt]:
        return (
            self._s.query(Debt)
            .filter(Debt.active == True)  # noqa: E712
            .order_by(Debt.start_date)
            .all()
        )

    def update(self, debt_id: int, **kwargs) -> Debt:
        debt = self.get(debt_id)
        for k, v in kwargs.items():
            setattr(debt, k, v)
        self._s.flush()
        return debt

    def deactivate(self, debt_id: int) -> Debt:
        return self.update(debt_id, active=False)

    def delete(self, debt_id: int) -> None:
        debt = self.get(debt_id)
        self._s.delete(debt)
        self._s.flush()

    # ------------------------------------------------------------------
    # Métricas
    # ------------------------------------------------------------------

    def active_for_period(self, period: date) -> list[Debt]:
        """Deudas activas cuyo rango cubre el mes/año de `period`."""
        p = _som(period)
        return [
            d for d in self.get_active()
            if _som(d.start_date) <= p <= _som(d.end_date)
        ]

    def amount_paid(self, debt_id: int) -> float:
        """Total acumulado pagado hasta el mes actual (inclusive)."""
        debt = self.get(debt_id)
        today = date.today()
        start = _som(debt.start_date)
        end   = _som(debt.end_date)
        t     = _som(today)
        if t < start:
            return 0.0
        paid_thru = min(t, end)
        return _months_between(start, paid_thru) * float(debt.monthly_amount)

    def amount_remaining(self, debt_id: int) -> float:
        """Saldo pendiente desde el próximo mes hasta el vencimiento."""
        debt   = self.get(debt_id)
        today  = date.today()
        start  = _som(debt.start_date)
        end    = _som(debt.end_date)
        t      = _som(today)
        total  = _months_between(start, end)
        paid_thru   = min(t, end)
        paid_months = _months_between(start, paid_thru) if t >= start else 0
        remaining   = max(total - paid_months, 0)
        return remaining * float(debt.monthly_amount)

    def progress(self, debt_id: int) -> float:
        """Fracción cancelada (0.0 – 1.0)."""
        debt  = self.get(debt_id)
        start = _som(debt.start_date)
        end   = _som(debt.end_date)
        total = _months_between(start, end)
        if total == 0:
            return 1.0
        today     = date.today()
        t         = _som(today)
        paid_thru = min(t, end)
        paid      = _months_between(start, paid_thru) if t >= start else 0
        return min(paid / total, 1.0)

    def status(self, debt_id: int) -> DebtStatus:
        """Resumen completo de una deuda."""
        debt = self.get(debt_id)
        start = _som(debt.start_date)
        end   = _som(debt.end_date)
        total = _months_between(start, end)
        today = date.today()
        t     = _som(today)
        paid_thru   = min(t, end)
        paid_months = _months_between(start, paid_thru) if t >= start else 0
        paid_months = min(paid_months, total)
        return DebtStatus(
            debt=debt,
            total_months=total,
            paid_months=paid_months,
            amount_paid=paid_months * float(debt.monthly_amount),
            amount_remaining=max(total - paid_months, 0) * float(debt.monthly_amount),
            progress_pct=min(paid_months / total, 1.0) if total > 0 else 1.0,
        )

    def all_statuses(self) -> list[DebtStatus]:
        return [self.status(d.id) for d in self.get_active()]
