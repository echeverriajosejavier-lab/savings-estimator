from datetime import datetime
from sqlalchemy import Integer, String, Numeric, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class ManualSavingsRecord(Base):
    __tablename__ = "manual_savings_records"

    id:               Mapped[int]      = mapped_column(Integer, primary_key=True, autoincrement=True)
    month_id:         Mapped[int]      = mapped_column(
                                          Integer, ForeignKey("months.id", ondelete="CASCADE"),
                                          nullable=False, unique=True)
    recorded_savings: Mapped[float]    = mapped_column(Numeric(14, 2), nullable=False)
    note:             Mapped[str|None] = mapped_column(String(500), nullable=True)
    created_at:       Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    month_ref: Mapped["Month"] = relationship("Month")  # noqa: F821

    def __repr__(self) -> str:
        return f"<ManualSavingsRecord month_id={self.month_id} recorded={self.recorded_savings}>"
