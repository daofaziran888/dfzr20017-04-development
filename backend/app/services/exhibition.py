"""展演活动领域服务：策划非遗展演活动，关联传承人和传习所。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.business import get_inheritor_names, get_workshop_names


class ExhibitionService(BaseModuleService):
    MODULE = "exhibition"
    ENTITY = "活动方案"
    OPERATION_TERM = "策划活动"
    ACTION_HOLD = None
    LIST_FIELDS = ["活动名称", "展演形式", "举办时间", "参与传承人", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["活动名称", "展演形式", "举办时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"策划活动": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        inheritor = values.get("参与传承人", "")
        if inheritor:
            names = get_inheritor_names()
            if inheritor not in names:
                values["备注说明"] = (values.get("备注说明", "") +
                                       f"[提醒：「{inheritor}」未在已确认传承人中找到]").strip()
        return super()._create_entry(values)