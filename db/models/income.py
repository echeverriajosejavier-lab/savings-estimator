from datetime import datetime, date
from sqlalchemy import Integer, String, Numeric, DateTime, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Income(Base):
    __tablename__ = "incomes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    month_id: Mapped[int] = mapped_column(Integer, ForeignKey("months.id"), nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)  # "sueldo", "freelance", etc.
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    entry_date: Mapped[date] = mapped_column(Date, default=date.today)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    month_ref: Mapped["Month"] = relationship("Month", back_populates="incomes")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Income month_id={self.month_id} source={self.source} amount={self.amount}>"
