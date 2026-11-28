"""Base domain model providing shared identity, timestamps, and confirmation state."""

from datetime import datetime
import uuid


class BaseRecord:
    """Base class for persisted financial and planning records."""

    def __init__(
        self,
        record_id: str | None = None,
        created_at: str | None = None,
        confirmed: bool = False,
        prefix: str = "REC",
    ) -> None:
        self._record_id = record_id or f"{prefix}-{uuid.uuid4().hex[:8].upper()}"
        self._created_at = created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._confirmed = bool(confirmed)

    @property
    def record_id(self) -> str:
        return self._record_id

    @property
    def created_at(self) -> str:
        return self._created_at

    @property
    def is_confirmed(self) -> bool:
        return self._confirmed

    def confirm(self) -> None:
        """Mark this record as confirmed by the user."""
        self._confirmed = True

    def unconfirm(self) -> None:
        """Reset confirmation status when the record is modified."""
        self._confirmed = False

    def to_dict(self) -> dict:
        """Serialize base metadata; subclasses extend this mapping."""
        return {
            "record_id": self._record_id,
            "created_at": self._created_at,
            "confirmed": self._confirmed,
        }
