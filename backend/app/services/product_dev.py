"""文创开发领域服务：基于非遗技艺开发文创产品，为合作交流提供基础。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.business import get_heritage_item_names


class ProductDevService(BaseModuleService):
    MODULE = "product_dev"
    ENTITY = "产品档案"
    OPERATION_TERM = "登记产品"
    ACTION_HOLD = None
    LIST_FIELDS = ["产品名称", "融入技艺", "设计稿号", "试产日期", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["产品名称", "融入技艺", "设计稿号"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"登记产品": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        craft = values.get("融入技艺", "")
        if craft and craft not in get_heritage_item_names():
            values["备注说明"] = (values.get("备注说明", "") +
                                   f"[提醒：融入技艺「{craft}」未在已确认非遗项目中找到]").strip()
        return super()._create_entry(values)