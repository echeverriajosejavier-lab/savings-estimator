"""Saldo acumulado, metas de ahorro y estado de deudas."""
from dataclasses import dataclass
from datetime import datetime, date
import numpy as np
from sqlalchemy.orm import Session

from db.models.balance import SavingsBalance, SavingsGoal
from services.savings import SavingsService, MonthlySavings
from services.debt import DebtService


@dataclass
class BalanceSummary:
    initial_balance:  float
    historical_total: float

    @property
    def total(self) -> float:
        return self.initial_balance + self.historical_total

    def print_report(self) -> None:
        print(f"Saldo acumulado: ${self.total:>12,.0f}")
        print(f"  Saldo inicial:      ${self.initial_balance:>10,.0f}")
        print(f"  Ahorros historicos: ${self.historical_total:>10,.0f}")


@dataclass
class GoalProgress:
    goal:            SavingsGoal
    accumulated:     float        # saldo total disponible
    avg_monthly:     float        # promedio de ahorro mensual historico

    @property
    def pct(self) -> float:
        if float(self.goal.target_amount) == 0:
            return 0.0
        return min(self.accumulated / float(self.goal.target_amount), 1.0)

    @property
    def remaining(self) -> float:
        return max(float(self.goal.target_amount) - self.accumulated, 0.0)

    @property
    def months_estimate(self) -> float | None:
        if self.avg_monthly <= 0 or self.remaining == 0:
            return None
        return self.remaining / self.avg_monthly

    def print_report(self) -> None:
        MESES = ["Ene","Feb","Mar","Abr","May","Jun",
                 "Jul","Ago","Sep","Oct","Nov","Dic"]
        print()
        print(f"Meta: {self.goal.name}")
        print(f"  Objetivo:     ${float(self.goal.target_amount):>10,.0f}")
        if self.goal.deadline:
            dl = self.goal.deadline
            print(f"  Fecha limite: {MESES[dl.month-1]} {dl.year}")
        print(f"  Acumulado:    ${self.accumulated:>10,.0f}  ({self.pct:.0%})")
        print(f"  Faltan:       ${self.remaining:>10,.0f}")
        if self.months_estimate is not None:
            m = self.months_estimate
            print(f"  Estimacion:   ~{m:.0f} mes{'es' if m != 1 else ''} al ritmo actual")
        else:
            print("  Estimacion:   meta alcanzada" if self.remaining == 0
                  else "  Estimacion:   ritmo insuficiente (ahorro promedio negativo)")


class BalanceService:
    def __init__(self, session: Session):
        self._session = session

    # ------------------------------------------------------------------
    # Saldo
    # ------------------------------------------------------------------

    def get_total_balance(self) -> BalanceSummary:
        row     = self._get_or_create_balance()
        history = SavingsService(self._session).get_all()
        hist_total = sum(float(r.savings) for r in history)
        return BalanceSummary(
            initial_balance=float(row.initial_balance),
            historical_total=hist_total,
        )

    def set_initial_balance(self, amount: float) -> None:
        row = self._get_or_create_balance()
        row.initial_balance = amount
        row.updated_at      = datetime.utcnow()
        self._session.flush()

    # ------------------------------------------------------------------
    # Metas
    # ------------------------------------------------------------------

    def get_active_goal(self) -> SavingsGoal | None:
        return (
            self._session.query(SavingsGoal)
            .filter(SavingsGoal.completed_at.is_(None))
            .order_by(SavingsGoal.created_at.desc())
            .first()
        )

    def set_goal(
        self,
        name:          str,
        target_amount: float,
        deadline:      date | None = None,
    ) -> SavingsGoal:
        goal = SavingsGoal(
            name=name,
            target_amount=target_amount,
            deadline=deadline,
        )
        self._session.add(goal)
        self._session.flush()
        return goal

    def complete_goal(self) -> SavingsGoal | None:
        goal = self.get_active_goal()
        if goal:
            goal.completed_at = datetime.utcnow()
            self._session.flush()
        return goal

    def goal_progress(self) -> GoalProgress | None:
        goal = self.get_active_goal()
        if not goal:
            return None

        summary = self.get_total_balance()
        history = SavingsService(self._session).get_all()

        avg_monthly = float(np.mean([float(r.savings) for r in history])) if history else 0.0

        return GoalProgress(
            goal=goal,
            accumulated=summary.total,
            avg_monthly=avg_monthly,
        )

    # ------------------------------------------------------------------
    # Deudas
    # ------------------------------------------------------------------

    def print_debts_report(self) -> None:
        svc = DebtService(self._session)
        statuses = svc.all_statuses()
        if not statuses:
            print("Sin deudas activas registradas.")
            return
        print("=" * 48)
        print("  ESTADO DE DEUDAS")
        print("=" * 48)
        for st in statuses:
            st.print_report()
            print()

    # ------------------------------------------------------------------
    # Interno
    # ------------------------------------------------------------------

    def _get_or_create_balance(self) -> SavingsBalance:
        row = self._session.query(SavingsBalance).first()
        if not row:
            row = SavingsBalance(initial_balance=0)
            self._session.add(row)
            self._session.flush()
        return row
