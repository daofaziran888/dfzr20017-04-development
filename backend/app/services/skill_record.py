"""技艺实录领域服务：记录非遗技艺影像资料，关联传承人和非遗项目。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.business import get_heritage_item_names, get_inheritor_names


class SkillRecordService(BaseModuleService):
    MODULE = "skill_record"
    ENTITY = "记录影像"
    OPERATION_TERM = "上传记录"
    ACTION_HOLD = None
    LIST_FIELDS = ["关联项目", "记录日期", "记录形式", "存储位置", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["关联项目", "记录日期", "记录形式"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"上传记录": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        # 校验关联项目
        project_name = values.get("关联项目", "")
        if project_name and project_name not in get_heritage_item_names():
            values["备注说明"] = (values.get("备注说明", "") +
                                   f"[提醒：「{project_name}」未在已确认非遗项目中找到]").strip()
        return super()._create_entry(values)