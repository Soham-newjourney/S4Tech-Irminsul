from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from backend.app.config import get_settings
from backend.app.core.audit import write_audit
from backend.app.core.deps import Db, require_role
from backend.app.core.schemas import Envelope, parse_object_id
from backend.app.db.client import Doc
from backend.app.modules.admin import reports, service
from backend.app.modules.admin.schemas import AnchorOut, AnchorVerifyOut, AuditLogOut, RejectIn
from backend.app.modules.batches import anchor as chain_anchor
from backend.app.modules.users.schemas import Role, UserOut, UserStatus

router = APIRouter(prefix="/admin", tags=["admin"])
Admin = Annotated[Doc, Depends(require_role("admin"))]
Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("/users", response_model=Envelope[list[UserOut]])
async def list_users(
    admin: Admin,
    db: Db,
    status: UserStatus | None = None,
    role: Role | None = None,
    limit: Limit = 50,
) -> Envelope[list[UserOut]]:
    users = await service.list_users(db, status, role, limit)
    return Envelope(data=users, meta={"count": len(users), "limit": limit})


@router.post("/users/{user_id}/approve", response_model=Envelope[UserOut])
async def approve(user_id: str, admin: Admin, db: Db) -> Envelope[UserOut]:
    oid = parse_object_id(user_id, "user")
    return Envelope(data=await service.decide(db, admin, oid, "active"))


@router.post("/users/{user_id}/reject", response_model=Envelope[UserOut])
async def reject(user_id: str, body: RejectIn, admin: Admin, db: Db) -> Envelope[UserOut]:
    oid = parse_object_id(user_id, "user")
    return Envelope(data=await service.decide(db, admin, oid, "rejected", body.reason))


@router.get("/audit-logs", response_model=Envelope[list[AuditLogOut]])
async def audit_logs(admin: Admin, db: Db, limit: Limit = 50) -> Envelope[list[AuditLogOut]]:
    rows = await service.list_audit_logs(db, limit)
    return Envelope(data=rows, meta={"count": len(rows), "limit": limit})


@router.get("/analytics", response_model=Envelope[dict])
async def analytics(admin: Admin, db: Db) -> Envelope[dict]:
    return Envelope(data=await reports.analytics(db))


@router.get("/exports/{kind}.csv")
async def export(
    kind: Literal["orders", "batches", "bookings", "ratings"], admin: Admin, db: Db
) -> Response:
    body, rows = await reports.export_csv(db, kind)
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="irminsul-{kind}.csv"',
            "X-Row-Count": str(rows),
            "Cache-Control": "no-store",
        },
    )


@router.post("/chain/anchors", status_code=201, response_model=Envelope[AnchorOut])
async def create_anchor(admin: Admin, db: Db) -> Envelope[AnchorOut]:
    doc = await chain_anchor.create_anchor(db, get_settings(), actor_id=admin["_id"])
    await write_audit(
        db,
        actor_id=admin["_id"],
        action="chain.anchor",
        target_type="chain",
        target_id=doc["_id"],
        details={"batch_count": doc["batch_count"], "external": doc["external"]["status"]},
    )
    return Envelope(data=AnchorOut.from_doc(doc))


@router.get("/chain/anchors", response_model=Envelope[list[AnchorVerifyOut]])
async def list_anchors(admin: Admin, db: Db, limit: Limit = 20) -> Envelope[list[AnchorVerifyOut]]:
    rows = await chain_anchor.verify_all(db, limit)
    return Envelope(data=[AnchorVerifyOut(**r) for r in rows], meta={"count": len(rows)})
