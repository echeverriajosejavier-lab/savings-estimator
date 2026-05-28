from datetime import datetime, date
from sqlalchemy import Integer, String, Numeric, DateTime, Date
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base


class SavingsBalance(Base):
    __tablename__ = "savings_balance"

    id:              Mapped[int]      = mapped_column(Integer, primary_key=True, autoincrement=True)
    initial_balance: Mapped[float]    = mapped_column(Numeric(14, 2), nullable=False, default=0)
    updated_at:      Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    def __repr__(self) -> str:
        return f"<SavingsBalance initial={self.initial_balance}>"


class SavingsGoal(Base):
    __tablename__ = "savings_goal"

    id:            Mapped[int]           = mapped_column(Integer, primary_key=True, autoincrement=True)
    name:          Mapped[str]           = mapped_column(String(200), nullable=False)
    target_amount: Mapped[float]         = mapped_column(Numeric(14, 2), nullable=False)
    deadline:      Mapped[date | None]   = mapped_column(Date, nullable=True)
    completed_at:  Mapped[datetime|None] = mapped_column(DateTime, nullable=True)
    created_at:    Mapped[datetime]      = mapped_column(DateTime, default=datetime.utcnow)

    @property
    def is_active(self) -> bool:
        return self.completed_at is None

    def __repr__(self) -> str:
        return f"<SavingsGoal name={self.name} target={self.target_amount}>"
