"""合作交流领域服务：签订合作协议，关联文创产品和知识产权。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class CooperationService(BaseModuleService):
    MODULE = "cooperation"
    ENTITY = "合作协议"
    OPERATION_TERM = "签订协议"
    ACTION_HOLD = None
    LIST_FIELDS = ["合作方", "合作内容", "签署日期", "协议期限", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["合作方", "合作内容", "签署日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"签订协议": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        content = values.get("合作内容", "")
        # 检查是否关联了已确认的文创产品
        products = [r for r in store.rows("product_dev")
                    if r.get("status") == "已确认"]
        matched = [p.get("产品名称", "") for p in products
                   if p.get("产品名称", "") in content]
        if not matched and products:
            values["备注说明"] = (values.get("备注说明", "") +
                                   "[提醒：合作内容未关联已确认的文创产品]").strip()
        return super()._create_entry(values)