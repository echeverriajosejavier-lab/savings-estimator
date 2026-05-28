from datetime import datetime, date
from sqlalchemy import Integer, String, Numeric, DateTime, Date, ForeignKey, Boolean, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from .base import Base


class ExpenseType(str, enum.Enum):
    fixed = "fixed"          # gasto fijo recurrente (alquiler, servicios)
    additional = "additional"  # gasto puntual del mes (salud, viaje)


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    month_id: Mapped[int] = mapped_column(Integer, ForeignKey("months.id"), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)  # "alquiler", "comida", etc.
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    expense_type: Mapped[ExpenseType] = mapped_column(
        Enum(ExpenseType, name="expense_type_enum"), nullable=False
    )
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    entry_date: Mapped[date] = mapped_column(Date, default=date.today)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    month_ref: Mapped["Month"] = relationship("Month", back_populates="expenses")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Expense month_id={self.month_id} category={self.category} amount={self.amount}>"
