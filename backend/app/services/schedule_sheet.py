"""拼场排期单领域服务：受理拼场申请、核对冲突并锁定各场上台位置。"""
from __future__ import annotations

from typing import Any

from app.scheduling import (
    APP_ACCEPTED,
    APP_INELIGIBLE,
    APP_LOSER,
    APP_PENDING,
    APP_WINNER,
    EXHIBITION_MODULE,
    SCHEDULE_MODULE,
    SHEET_DRAFT,
    SHEET_LOCKED,
    SHEET_OPEN,
    SHEET_WITHDRAWN,
    evaluate_application,
    find_open_sheet,
    parse_datetime,
)
from app.services.base import BaseModuleService
from app.store import store


class ScheduleSheetService(BaseModuleService):
    MODULE = SCHEDULE_MODULE
    ENTITY = "拼场排期单"
    OPERATION_TERM = "提交拼场申请"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "排期单号", "舞台", "开始时刻", "结束时刻", "关联节庆", "中标活动",
        "登记编号", "负责人", "生效版本", "备注说明",
    ]
    REQUIRED_FIELDS = ["舞台", "开始时刻", "结束时刻"]
    STATUS_ORDER = [SHEET_DRAFT, SHEET_OPEN, SHEET_LOCKED, SHEET_WITHDRAWN]
    ACTION_RULES = {
        "撤回记录": SHEET_WITHDRAWN,
    }
    NEGATIVE_ACTIONS = ["撤回记录"]

    # ---- 排期单登记：实际语义是「提交一份拼场申请」 ----
    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        with store.edit(self.MODULE):
            stage = str(values.get("舞台") or "").strip()
            start = parse_datetime(values.get("开始时刻"))
            end = parse_datetime(values.get("结束时刻"))
            missing = [
                field for field in self.REQUIRED_FIELDS
                if not str(values.get(field) or "").strip()
            ]
            if missing:
                return None, missing
            if start is None or end is None:
                return None, ["开始时刻或结束时刻无法识别，请使用「YYYY-MM-DD HH:MM」格式"]
            if end <= start:
                return None, ["结束时刻必须晚于开始时刻"]

            rows = store.rows(self.MODULE)
            # 同一舞台同一档期只出一张可用排期单，后续申请归集进来。
            sheet = find_open_sheet(stage, start, end)
            if sheet is None:
                sheet = self._new_sheet(rows, values, stage, start, end)
                rows.append(sheet)
            application = self._build_application(sheet, values)
            sheet.setdefault("申请列表", []).append(application)
            self._refresh_sheet(sheet)
            return sheet, []

    def _new_sheet(
        self,
        rows: list[dict[str, Any]],
        values: dict[str, Any],
        stage: str,
        start: Any,
        end: Any,
    ) -> dict[str, Any]:
        sheet_id = max((int(row.get("id", 0)) for row in rows), default=0) + 1
        evaluation = evaluate_application(values)
        return {
            "id": sheet_id,
            "status": SHEET_DRAFT,
            "pending": True,
            "abnormal": False,
            "排期单号": f"SCH-{sheet_id:04d}",
            "舞台": stage,
            "开始时刻": start.strftime("%Y-%m-%d %H:%M"),
            "结束时刻": end.strftime("%Y-%m-%d %H:%M"),
            "关联节庆": evaluation.get("festival_name", ""),
            "中标活动": "",
            "登记编号": f"SCH-{sheet_id:04d}",
            "负责人": str(values.get("负责人") or ""),
            "生效版本": "v1",
            "备注说明": str(values.get("备注说明") or ""),
            "申请列表": [],
            "中标申请": None,
        }

    def _build_application(self, sheet: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
        evaluation = evaluate_application(values)
        applications = sheet.get("申请列表", [])
        app_id = max((int(item.get("id", 0)) for item in applications), default=0) + 1
        return {
            "id": app_id,
            "applicant": str(values.get("申请统筹") or values.get("负责人") or ""),
            "exhibition_id": evaluation.get("exhibition_id"),
            "exhibition_name": evaluation.get("exhibition_name"),
            "performers": evaluation.get("performers", []),
            "status": APP_PENDING,
            "eligible": evaluation.get("eligible", False),
            "problems": evaluation.get("problems", []),
            "stage_conflicts": evaluation.get("stage_conflicts", []),
            "performer_conflicts": evaluation.get("performer_conflicts", []),
            "remark": str(values.get("申请说明") or values.get("备注说明") or ""),
        }

    # ---- 排期单动作：受理申请、锁定档期、撤回 ----
    def run_action(self, entry_id: int, action: str, payload: dict[str, Any] | None = None):
        # 跨模块回写（中标活动绑定）只能在排期单事务提交之后进行，
        # 否则 store 只会提交当前模块，展演活动上的写入会丢失。
        binding: dict[str, Any] | None = None
        with store.edit(self.MODULE):
            result = self._dispatch(entry_id, action, payload or {})
            sheet, _ = result
            if sheet is not None and action == "锁定档期" and sheet.get("status") == SHEET_LOCKED:
                binding = {
                    "exhibition_id": (sheet.get("中标申请") or {}).get("exhibition_id"),
                    "sheet_no": sheet.get("排期单号", ""),
                    "slot": f"{sheet.get('开始时刻')} 至 {sheet.get('结束时刻')}",
                    "stage": sheet.get("舞台", ""),
                }
        if binding is not None:
            self._bind_exhibition(binding)
        return result

    def _dispatch(
        self, entry_id: int, action: str, payload: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        sheet = store.find(self.MODULE, entry_id)
        if sheet is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        if action == "受理申请":
            return self._accept(sheet, payload)
        if action == "锁定档期":
            return self._lock(sheet, payload)
        if action == "撤回记录":
            return self._withdraw(sheet)
        return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

    def _accept(self, sheet: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        if sheet["status"] == SHEET_LOCKED:
            return None, "排期单已锁定，不再受理新的拼场申请"
        target_id = payload.get("application_id")
        applications = sheet.get("申请列表", [])
        if target_id is None:
            targets = list(applications)
        else:
            targets = [a for a in applications if a.get("id") == target_id]
        if not targets:
            return None, "排期单上没有匹配的待受理申请"
        for application in targets:
            if application.get("status") != APP_PENDING:
                continue
            evaluation = evaluate_application(self._application_values(sheet, application))
            application["eligible"] = evaluation["eligible"]
            application["problems"] = evaluation["problems"]
            application["stage_conflicts"] = evaluation["stage_conflicts"]
            application["performer_conflicts"] = evaluation["performer_conflicts"]
            if evaluation["eligible"]:
                application["status"] = APP_ACCEPTED
            else:
                application["status"] = APP_INELIGIBLE
        self._refresh_sheet(sheet)
        return sheet, "拼场申请已受理，资格与冲突核验结果已标注"

    def _lock(self, sheet: dict[str, Any], payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        if sheet["status"] == SHEET_LOCKED:
            return None, "该档期已经锁定，一张排期单只能锁定一次"
        if sheet["status"] == SHEET_WITHDRAWN:
            return None, "排期单已撤回，无法锁定"

        # 锁定前重新核验，确保受理之后没有新的已锁定排期制造冲突。
        eligible: list[dict[str, Any]] = []
        for application in sheet.get("申请列表", []):
            evaluation = evaluate_application(self._application_values(sheet, application))
            application["eligible"] = evaluation["eligible"]
            application["problems"] = evaluation["problems"]
            application["stage_conflicts"] = evaluation["stage_conflicts"]
            application["performer_conflicts"] = evaluation["performer_conflicts"]
            if application.get("status") == APP_ACCEPTED and evaluation["eligible"]:
                eligible.append(application)

        if not eligible:
            self._refresh_sheet(sheet)
            return None, "没有同时满足「已受理且资格符合」的申请，暂不能锁定档期"

        chosen_id = payload.get("application_id")
        winner = next(
            (item for item in eligible if item.get("id") == chosen_id), None
        )
        if winner is None:
            # 两份申请同档同资格时按申请先后确定次序，先报先得，结果可追溯。
            winner = min(eligible, key=lambda item: int(item.get("id", 0)))

        winner["status"] = APP_WINNER
        for application in sheet["申请列表"]:
            if application is winner:
                continue
            if application.get("status") in (APP_ACCEPTED, APP_INELIGIBLE, APP_PENDING):
                application["status"] = APP_LOSER

        sheet["status"] = SHEET_LOCKED
        sheet["pending"] = False
        sheet["abnormal"] = False
        sheet["中标申请"] = {
            "application_id": winner.get("id"),
            "applicant": winner.get("applicant", ""),
            "exhibition_id": winner.get("exhibition_id"),
            "exhibition_name": winner.get("exhibition_name", ""),
            "performers": winner.get("performers", []),
            "slot": f"{sheet['开始时刻']} 至 {sheet['结束时刻']}",
        }
        sheet["中标活动"] = winner.get("exhibition_name", "")
        return sheet, f"档期已锁定给「{sheet['中标活动'] or winner.get('applicant', '')}」，未排上的班次可另报档期"

    def _withdraw(self, sheet: dict[str, Any]) -> tuple[dict[str, Any], str]:
        sheet["status"] = SHEET_WITHDRAWN
        sheet["pending"] = False
        sheet["abnormal"] = True
        return sheet, "拼场排期单已撤回"

    # ---- 辅助方法 ----
    def _application_values(self, sheet: dict[str, Any], application: dict[str, Any]) -> dict[str, Any]:
        return {
            "舞台": sheet.get("舞台", ""),
            "开始时刻": sheet.get("开始时刻", ""),
            "结束时刻": sheet.get("结束时刻", ""),
            "展演活动ID": application.get("exhibition_id"),
            "展演活动名称": application.get("exhibition_name", ""),
            "上台传承人": "、".join(application.get("performers", [])),
            "申请统筹": application.get("applicant", ""),
        }

    def _refresh_sheet(self, sheet: dict[str, Any]) -> None:
        """根据申请状态回写排期单整体状态；锁定与撤回不在此处覆盖。"""
        if sheet["status"] in (SHEET_LOCKED, SHEET_WITHDRAWN):
            return
        applications = sheet.get("申请列表", [])
        has_open = any(item.get("status") in (APP_PENDING, APP_ACCEPTED) for item in applications)
        sheet["status"] = SHEET_OPEN if has_open else SHEET_DRAFT
        sheet["pending"] = has_open
        sheet["abnormal"] = any(item.get("status") == APP_INELIGIBLE for item in applications)

    def _bind_exhibition(self, binding: dict[str, Any]) -> None:
        """中标活动回写排期单与所获时段；未排上的班次保持草稿，不能据此进场。

        在排期单事务提交后独立开启展演活动事务，保证跨模块写入真正落库。
        """
        exhibition_id = binding.get("exhibition_id")
        if exhibition_id is None:
            return
        with store.edit(EXHIBITION_MODULE):
            exhibition = next(
                (row for row in store.rows(EXHIBITION_MODULE) if row.get("id") == exhibition_id),
                None,
            )
            if exhibition is None:
                return
            sheet_no = binding["sheet_no"]
            slot_text = binding["slot"]
            exhibition["关联排期单"] = sheet_no
            exhibition["锁定档期"] = slot_text
            exhibition["锁定舞台"] = binding["stage"]
            exhibition["备注说明"] = (
                str(exhibition.get("备注说明") or "")
                + f"[拼场排期单{sheet_no}已锁定上台位置：{binding['stage']} {slot_text}]"
            ).strip()
