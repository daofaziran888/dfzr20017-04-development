"""民俗节庆领域服务：安排非遗相关民俗节庆活动。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class FestivalService(BaseModuleService):
    MODULE = "festival"
    ENTITY = "节庆安排"
    OPERATION_TERM = "安排节庆"
    ACTION_HOLD = None
    LIST_FIELDS = ["节庆名称", "举办地点", "时间安排", "参与项目", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["节庆名称", "举办地点", "时间安排"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"安排节庆": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]