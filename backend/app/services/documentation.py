"""文献档案领域服务：编目入库非遗相关文献，为数字化和修复提供基础。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService


class DocumentationService(BaseModuleService):
    MODULE = "documentation"
    ENTITY = "文献条目"
    OPERATION_TERM = "编目入库"
    ACTION_HOLD = None
    LIST_FIELDS = ["文献标题", "文献类型", "索引编号", "入库日期", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["文献标题", "文献类型", "索引编号"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"编目入库": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]