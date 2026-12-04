"""拼场排期接口：有效档期查询、拼场申请受理与档期锁定。

与通用资源路由分工：
- GET  /api/scheduling/festival-slots   从节庆视图取得有效档期及占用情况
- GET  /api/scheduling/sheets           可用拼场排期单（申请与结果可追溯）
- POST /api/scheduling/sheets           提交拼场申请（同舞台同档期归集到同一张单）
- POST /api/scheduling/sheets/{id}/actions  受理申请 / 锁定档期 / 撤回
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.scheduling import available_sheets, festival_slots
from app.schemas import ActionResult
from app.services import service_for

router = APIRouter(prefix="/api/scheduling", tags=["拼场排期"])


class ApplicationPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class SheetActionPayload(BaseModel):
    action: str
    application_id: int | None = None
    remark: str | None = None


@router.get("/festival-slots")
def list_festival_slots(festival_id: int | None = None) -> dict[str, Any]:
    """节庆视图的有效档期：含舞台、时段以及已锁定占用，供排期核对。"""
    slots = festival_slots(festival_id)
    return {"items": slots, "total": len(slots)}


@router.get("/sheets")
def list_sheets() -> dict[str, Any]:
    """等待结果的统筹在此查明能否让原班演出；仅返回未撤回的可用排期单。"""
    items = available_sheets()
    return {"items": items, "total": len(items)}


@router.post("/sheets", response_model=ActionResult)
def submit_application(payload: ApplicationPayload) -> ActionResult:
    """提交拼场申请；同一舞台同一档期的多份申请归集到同一张排期单。"""
    service = service_for("schedule_sheet")
    entry, missing = service.create_entry(payload.values)
    if missing:
        return ActionResult(ok=False, message=f"申请未受理：{'、'.join(missing)}")
    return ActionResult(ok=True, message="拼场申请已提交，等待统筹受理", entry=entry)


@router.post("/sheets/{sheet_id}/actions", response_model=ActionResult)
def sheet_action(sheet_id: int, payload: SheetActionPayload) -> ActionResult:
    service = service_for("schedule_sheet")
    entry, message = service.run_action(
        sheet_id, payload.action.strip(),
        {"application_id": payload.application_id, "remark": payload.remark},
    )
    return ActionResult(ok=entry is not None, message=message, entry=entry)
