"""年度报告领域服务：汇总各模块数据生成年度保护报告。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.business import aggregate_annual_data


class AnnualReportService(BaseModuleService):
    MODULE = "annual_report"
    ENTITY = "年报档案"
    OPERATION_TERM = "提交年报"
    ACTION_HOLD = None
    LIST_FIELDS = ["报告年度", "完成事项", "资金使用", "下年计划", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["报告年度", "完成事项", "资金使用"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"提交年报": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        year = values.get("报告年度", "")
        if year:
            # 聚合数据作为年报参考
            try:
                summary = aggregate_annual_data(year)
                values["备注说明"] = (values.get("备注说明", "") +
                                       f"[系统聚合：{summary['total_confirmed_records']}条已确认记录，"
                                       f"濒危项目{summary['endangered_items']}个，"
                                       f"资金总额{summary['total_funding']:.0f}元]").strip()
            except Exception:
                pass
        return super()._create_entry(values)