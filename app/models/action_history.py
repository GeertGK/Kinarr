"""Action history model for undo capability."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ActionHistory(Base):
    """Records of actions taken for undo capability."""

    __tablename__ = "action_history"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Action type: move, rename, delete, create_screenshot, create_nfo
    action_type: Mapped[str] = mapped_column(String(50), index=True)

    # Entity info
    entity_type: Mapped[str] = mapped_column(String(50))  # file, collection, show, etc.
    entity_id: Mapped[int | None] = mapped_column(nullable=True)

    # Action details (JSON)
    action_data: Mapped[str] = mapped_column(Text)  # JSON with action details

    # Undo data (JSON) - what's needed to reverse the action
    undo_data: Mapped[str] = mapped_column(Text)

    # Status
    undone: Mapped[bool] = mapped_column(default=False)
    undone_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<ActionHistory(id={self.id}, type='{self.action_type}')>"
