from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class RejectIn(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


class AuditLogOut(BaseModel):
    id: str
    actor_id: str
    action: str
    target_type: str
    target_id: str
    details: dict[str, Any]
    created_at: datetime


class AnchorOut(BaseModel):
    id: str
    digest: str
    batch_count: int
    created_at: datetime
    external_status: str
    external_receipt: str | None
    external_error: str | None

    @classmethod
    def from_doc(cls, doc: dict) -> "AnchorOut":
        ext = doc.get("external", {})
        return cls(
            id=str(doc["_id"]),
            digest=doc["digest"],
            batch_count=doc["batch_count"],
            created_at=doc["created_at"],
            external_status=ext.get("status", "unknown"),
            external_receipt=ext.get("receipt"),
            external_error=ext.get("error"),
        )


class AnchorVerifyOut(BaseModel):
    anchor_id: str
    created_at: datetime
    batch_count: int
    digest_intact: bool
    changed_batches: list[str]
    missing_batches: list[str]
    valid: bool
    external_status: str
