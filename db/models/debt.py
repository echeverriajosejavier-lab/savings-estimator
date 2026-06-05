from datetime import datetime, date
from sqlalchemy import Integer, String, Numeric, DateTime, Date, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Debt(Base):
    __tablename__ = "debts"

    id:             Mapped[int]      = mapped_column(Integer, primary_key=True, autoincrement=True)
    name:           Mapped[str]      = mapped_column(String(200), nullable=False)
    monthly_amount: Mapped[float]    = mapped_column(Numeric(14, 2), nullable=False)
    start_date:     Mapped[date]     = mapped_column(Date, nullable=False)
    end_date:       Mapped[date]     = mapped_column(Date, nullable=False)
    active:         Mapped[bool]     = mapped_column(Boolean, nullable=False, default=True)
    created_at:     Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    def __repr__(self) -> str:
        return f"<Debt name={self.name} monthly={self.monthly_amount}>"


class CreditCardExpense(Base):
    __tablename__ = "credit_card_expenses"

    id:          Mapped[int]      = mapped_column(Integer, primary_key=True, autoincrement=True)
    month_id:    Mapped[int]      = mapped_column(Integer, ForeignKey("months.id", ondelete="CASCADE"),
                                                  nullable=False)
    description: Mapped[str]      = mapped_column(String(300), nullable=False)
    amount:      Mapped[float]    = mapped_column(Numeric(14, 2), nullable=False)
    created_at:  Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    month_ref: Mapped["Month"] = relationship("Month")  # noqa: F821

    def __repr__(self) -> str:
        return f"<CreditCardExpense month_id={self.month_id} desc={self.description} amount={self.amount}>"
