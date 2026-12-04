"""展演活动领域服务：策划非遗展演活动，关联传承人和传习所。

策划活动（确认活动方案）必须凭已锁定的拼场排期单进行：
- 服务端请求须关联排期单，并保存排期单核定的舞台与时段；
- 未排上的班次只能保留草稿另报，不能据未确认的档期安排设备进场。
"""
from __future__ import annotations

from typing import Any

from app.scheduling import SCHEDULE_MODULE, SHEET_LOCKED
from app.services.base import BaseModuleService
from app.business import get_inheritor_names
from app.store import store


class ExhibitionService(BaseModuleService):
    MODULE = "exhibition"
    ENTITY = "活动方案"
    OPERATION_TERM = "策划活动"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "活动名称", "展演形式", "举办时间", "参与传承人",
        "关联排期单", "锁定档期", "锁定舞台",
        "登记编号", "负责人", "生效版本", "备注说明",
    ]
    REQUIRED_FIELDS = ["活动名称", "展演形式", "举办时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"策划活动": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        inheritor = values.get("参与传承人", "")
        if inheritor:
            names = get_inheritor_names()
            # 支持以顿号/逗号登记多名传承人，逐名核验。
            members = [part.strip() for part in str(inheritor).replace("，", "、").replace(",", "、").split("、") if part.strip()]
            unknown = [name for name in members if name not in names]
            if unknown:
                values["备注说明"] = (values.get("备注说明", "") +
                                       f"[提醒：「{'、'.join(unknown)}」未在已确认传承人中找到]").strip()
        return super()._create_entry(values)

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        if action == "策划活动":
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
            problem = self._check_locked_sheet(entry)
            if problem:
                return None, problem
        return super()._run_action(entry_id, action)

    def _check_locked_sheet(self, entry: dict[str, Any]) -> str | None:
        """核验活动方案是否关联了本活动中标的已锁定拼场排期单。"""
        sheet_no = str(entry.get("关联排期单") or "").strip()
        if not sheet_no:
            return (
                "策划活动须先关联已锁定的拼场排期单并保存所获时段；"
                "未排上的班次请保留草稿另报，不能据未确认档期安排设备进场"
            )
        sheet = next(
            (row for row in store.rows(SCHEDULE_MODULE) if row.get("排期单号") == sheet_no),
            None,
        )
        if sheet is None or sheet.get("status") != SHEET_LOCKED:
            return f"排期单「{sheet_no}」尚未锁定，不能据此策划活动或安排进场"
        winner = sheet.get("中标申请") or {}
        if winner.get("exhibition_id") != entry.get("id"):
            return f"排期单「{sheet_no}」的中标活动不是本方案，未排上的班次可另报档期"
        locked_slot = f"{sheet.get('开始时刻')} 至 {sheet.get('结束时刻')}"
        if entry.get("锁定档期") and entry.get("锁定档期") != locked_slot:
            return (
                f"活动保存的时段「{entry.get('锁定档期')}」与排期单核定时段「{locked_slot}」"
                "不一致，请以排期单为准重新保存"
            )
        if entry.get("锁定舞台") and entry.get("锁定舞台") != sheet.get("舞台"):
            return (
                f"活动保存的舞台「{entry.get('锁定舞台')}」与排期单核定舞台「{sheet.get('舞台')}」"
                "不一致，请以排期单为准重新保存"
            )
        return None
