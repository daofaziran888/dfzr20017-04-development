"""传习所领域服务：登记传习场所，作为授徒和展演的载体。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService


class WorkshopService(BaseModuleService):
    MODULE = "workshop"
    ENTITY = "传习场所"
    OPERATION_TERM = "登记场所"
    ACTION_HOLD = None
    LIST_FIELDS = ["场所名称", "依托单位", "学员容量", "开设课程", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["场所名称", "依托单位", "学员容量"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"登记场所": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]