"""CRUD para gastos de tarjeta de crédito por mes."""
from sqlalchemy.orm import Session

from db.models.debt import CreditCardExpense


class CreditCardService:
    def __init__(self, session: Session):
        self._s = session

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def add(self, month_id: int, description: str, amount: float) -> CreditCardExpense:
        row = CreditCardExpense(month_id=month_id, description=description, amount=amount)
        self._s.add(row)
        self._s.flush()
        return row

    def get(self, expense_id: int) -> CreditCardExpense:
        row = self._s.get(CreditCardExpense, expense_id)
        if row is None:
            raise ValueError(f"CreditCardExpense id={expense_id} not found")
        return row

    def get_for_month(self, month_id: int) -> list[CreditCardExpense]:
        return (
            self._s.query(CreditCardExpense)
            .filter(CreditCardExpense.month_id == month_id)
            .order_by(CreditCardExpense.id)
            .all()
        )

    def total_for_month(self, month_id: int) -> float:
        rows = self.get_for_month(month_id)
        return sum(float(r.amount) for r in rows)

    def update(self, expense_id: int, **kwargs) -> CreditCardExpense:
        row = self.get(expense_id)
        for k, v in kwargs.items():
            setattr(row, k, v)
        self._s.flush()
        return row

    def delete(self, expense_id: int) -> None:
        row = self.get(expense_id)
        self._s.delete(row)
        self._s.flush()

    def delete_for_month(self, month_id: int) -> int:
        rows = self.get_for_month(month_id)
        for r in rows:
            self._s.delete(r)
        self._s.flush()
        return len(rows)
