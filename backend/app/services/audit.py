"""专家评审领域服务：评审项目申请，审核经费和濒危评估。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.business import get_heritage_item_names, get_endangerment_level


class AuditService(BaseModuleService):
    MODULE = "audit"
    ENTITY = "评审意见"
    OPERATION_TERM = "提交评审"
    ACTION_HOLD = None
    LIST_FIELDS = ["评审项目", "评审专家", "评审结论", "评审日期", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["评审项目", "评审专家", "评审结论"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交评审": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        project = values.get("评审项目", "")
        if project and project not in get_heritage_item_names():
            values["备注说明"] = (values.get("备注说明", "") +
                                   f"[提醒：「{project}」未在已确认非遗项目中找到]").strip()

        # 附带濒危信息辅助评审
        level = get_endangerment_level(project)
        if level:
            values["备注说明"] = (values.get("备注说明", "") +
                                   f"[评审参考：该项目濒危等级为{level}]").strip()

        return super()._create_entry(values)