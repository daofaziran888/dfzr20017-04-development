"""拼场排期领域逻辑：解析有效档期、核验申请资格、检查舞台与传承人冲突。

规则要点（与业务口径一致）：
- 同一舞台的生效时段不能重叠；上一场结束时刻等于下一场开始时刻允许拼场。
- 同一传承人即使分属不同舞台也不能同时上台，冲突须能指明具体的两场活动。
- 同一舞台同一档期只会生成一张可用的拼场排期单，重复申请归集到同一张单。
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from app.store import store

SCHEDULE_MODULE = "schedule_sheet"
EXHIBITION_MODULE = "exhibition"
FESTIVAL_MODULE = "festival"

# 民俗节庆默认舞台：节庆资料未写明舞台时，按其举办地点统一归集。
DEFAULT_STAGE = "民俗主舞台"

# 申请状态
APP_PENDING = "待受理"
APP_ACCEPTED = "已受理"
APP_INELIGIBLE = "资格不符"
APP_WINNER = "已排上"
APP_LOSER = "未排上"

# 排期单状态
SHEET_DRAFT = "待受理"
SHEET_OPEN = "可拼场"
SHEET_LOCKED = "已锁定"
SHEET_WITHDRAWN = "已撤回"

# 允许把「2026-09-25」「2026/09/25 14:00」「2026年9月25日 14时」等写法统一解析。
_DATETIME_PATTERNS = [
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y/%m/%d %H:%M:%S",
    "%Y年%m月%d日 %H:%M",
    "%Y年%m月%d日 %H时%M分",
    "%Y年%m月%d日 %H时",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y年%m月%d日",
]

# 从一段文本里抓取「开始~结束」形式的时间窗。
_WINDOW_RE = re.compile(
    r"(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?(?:\s*\d{1,2}[:时]\d{0,2}分?)?)"
    r"\s*(?:-|~|—|–|至|到)\s*"
    r"(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?(?:\s*\d{1,2}[:时]\d{0,2}分?)?)"
)
_BARE_DATE_RE = re.compile(r"\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?")


def parse_datetime(text: Any) -> datetime | None:
    """把常见日期时间写法解析成 datetime；无法解析时返回 None。"""
    if isinstance(text, datetime):
        return text
    if not text:
        return None
    raw = str(text).strip()
    normalized = (
        raw.replace("／", "/")
        .replace("：", ":")
        .replace("－", "-")
        .replace("–", "-")
        .replace("—", "-")
    )
    for pattern in _DATETIME_PATTERNS:
        try:
            parsed = datetime.strptime(normalized, pattern)
        except ValueError:
            continue
        if "%H" not in pattern:
            # 只有日期时按全天档期处理：00:00 到次日 00:00。
            return parsed
        return parsed
    return None


def parse_festival_windows(text: Any) -> list[tuple[datetime, datetime, str]]:
    """从节庆「时间安排」文本中提取有效时间窗。

    返回 (开始, 结束, 原文片段)；只写日期的窗口按当日全天（至次日零点）处理。
    """
    if not text:
        return []
    raw = str(text)
    windows: list[tuple[datetime, datetime, str]] = []
    for match in _WINDOW_RE.finditer(raw):
        start_text, end_text = match.group(1), match.group(2)
        start = parse_datetime(start_text)
        end = parse_datetime(end_text)
        if start is None or end is None:
            continue
        # 结束文本若只精确到日期，按当日 24:00（次日零点）收口。
        if len(_BARE_DATE_RE.findall(end_text)) and not re.search(r"\d{1,2}[:时]", end_text):
            end = end + timedelta(days=1)
        if end <= start:
            continue
        windows.append((start, end, match.group(0).strip()))
    if windows:
        return windows
    # 没有显式区间时，单个日期按全天档期处理。
    for match in _BARE_DATE_RE.finditer(raw):
        day = parse_datetime(match.group(0))
        if day is not None:
            windows.append((day, day + timedelta(days=1), match.group(0).strip()))
    return windows


def windows_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    """半开区间判定：上一场结束时刻等于下一场开始时刻不算重叠，可以拼场。"""
    return start_a < end_b and start_b < end_a


def format_slot(start: datetime, end: datetime) -> str:
    return f"{start:%Y-%m-%d %H:%M} 至 {end:%Y-%m-%d %H:%M}"


def confirmed_festivals() -> list[dict[str, Any]]:
    """已确认、可对外提供有效档期的民俗节庆安排。"""
    return [
        row for row in store.rows(FESTIVAL_MODULE)
        if row.get("status") == "已确认"
    ]


def _stage_of(festival: dict[str, Any]) -> str:
    return str(festival.get("举办地点") or DEFAULT_STAGE).strip() or DEFAULT_STAGE


def festival_slots(festival_id: int | None = None) -> list[dict[str, Any]]:
    """把节庆视图里的有效档期整理成舞台/档期列表，并标注排期占用情况。"""
    locked = locked_segments()
    result: list[dict[str, Any]] = []
    for festival in confirmed_festivals():
        if festival_id is not None and festival.get("id") != festival_id:
            continue
        stage = _stage_of(festival)
        for start, end, raw in parse_festival_windows(festival.get("时间安排")):
            occupied = [
                item for item in locked
                if item["stage"] == stage and windows_overlap(start, end, item["start"], item["end"])
            ]
            result.append({
                "festival_id": festival.get("id"),
                "festival_name": festival.get("节庆名称", ""),
                "stage": stage,
                "start": start.strftime("%Y-%m-%d %H:%M"),
                "end": end.strftime("%Y-%m-%d %H:%M"),
                "raw": raw,
                "locked": bool(occupied),
                "occupied_by": [
                    {"sheet_id": item["sheet_id"], "sheet_no": item["sheet_no"],
                     "exhibition_id": item["exhibition_id"], "exhibition_name": item["exhibition_name"],
                     "slot": format_slot(item["start"], item["end"])}
                    for item in occupied
                ],
            })
    return result


def find_open_sheet(stage: str, start: datetime, end: datetime) -> dict[str, Any] | None:
    """同一舞台同一档期只允许一张可受理的排期单；重复申请回到同一张单。"""
    for sheet in store.rows(SCHEDULE_MODULE):
        if sheet.get("status") in (SHEET_LOCKED, SHEET_WITHDRAWN):
            continue
        if sheet.get("舞台") != stage:
            continue
        if sheet.get("开始时刻") == start.strftime("%Y-%m-%d %H:%M") and \
                sheet.get("结束时刻") == end.strftime("%Y-%m-%d %H:%M"):
            return sheet
    return None


def locked_segments() -> list[dict[str, Any]]:
    """已锁定排期单对应的舞台占用段，是舞台冲突判定的唯一权威口径。"""
    segments: list[dict[str, Any]] = []
    for sheet in store.rows(SCHEDULE_MODULE):
        if sheet.get("status") != SHEET_LOCKED:
            continue
        start = parse_datetime(sheet.get("开始时刻"))
        end = parse_datetime(sheet.get("结束时刻"))
        if start is None or end is None:
            continue
        winner = sheet.get("中标申请") or {}
        segments.append({
            "sheet_id": sheet.get("id"),
            "sheet_no": sheet.get("排期单号", ""),
            "stage": sheet.get("舞台", ""),
            "start": start,
            "end": end,
            "exhibition_id": winner.get("exhibition_id"),
            "exhibition_name": winner.get("exhibition_name", ""),
            "performers": winner.get("performers", []),
        })
    return segments


def _exhibition_for(values: dict[str, Any]) -> dict[str, Any] | None:
    exhibition_id = values.get("展演活动ID")
    if exhibition_id in (None, ""):
        return None
    try:
        exhibition_id = int(exhibition_id)
    except (TypeError, ValueError):
        return None
    return next(
        (row for row in store.rows(EXHIBITION_MODULE) if row.get("id") == exhibition_id),
        None,
    )


def _performers_of(exhibition: dict[str, Any] | None, fallback: str) -> list[str]:
    # 统筹在申请中显式提交的成员名单优先（对应「持已确认可到场的成员名单申请」）；
    # 未显式提交时，回退到展演活动登记的参与传承人。
    raw = str(fallback or "").strip()
    if not raw and exhibition is not None:
        raw = str(exhibition.get("参与传承人", "") or "")
    names: list[str] = []
    for part in re.split(r"[、,，;；/\s]+", raw):
        name = part.strip()
        if name and name not in names:
            names.append(name)
    return names


def _within_festival(stage: str, start: datetime, end: datetime) -> dict[str, Any] | None:
    """核对申请档期是否落在某场已确认节庆的有效档期之内。"""
    for festival in confirmed_festivals():
        if _stage_of(festival) != stage:
            continue
        for win_start, win_end, _ in parse_festival_windows(festival.get("时间安排")):
            if win_start <= start and end <= win_end:
                return festival
    return None


def evaluate_application(values: dict[str, Any]) -> dict[str, Any]:
    """核验一份拼场申请的资格，返回结构化结论与可直接展示的冲突说明。

    冲突对象始终带具体两场活动名称，便于统筹核对。
    """
    problems: list[str] = []
    stage_conflicts: list[dict[str, Any]] = []
    performer_conflicts: list[dict[str, Any]] = []

    stage = str(values.get("舞台") or "").strip()
    start = parse_datetime(values.get("开始时刻"))
    end = parse_datetime(values.get("结束时刻"))
    exhibition = _exhibition_for(values)
    exhibition_name = str(
        values.get("展演活动名称")
        or (exhibition.get("活动名称") if exhibition else "")
        or "未命名展演"
    )
    performers = _performers_of(exhibition, str(values.get("上台传承人", "")))

    if not stage:
        problems.append("缺少舞台信息")
    if start is None:
        problems.append("开始时刻无法识别，请使用「YYYY-MM-DD HH:MM」格式")
    if end is None:
        problems.append("结束时刻无法识别，请使用「YYYY-MM-DD HH:MM」格式")
    if start is not None and end is not None and end <= start:
        problems.append("结束时刻必须晚于开始时刻")

    confirmed_inheritors = {
        row.get("姓名") for row in store.rows("inheritor") if row.get("status") == "已确认"
    }
    missing_members = [name for name in performers if name not in confirmed_inheritors]
    if missing_members:
        problems.append(
            "上台成员未全部取得已确认传承人资格：" + "、".join(missing_members)
        )

    festival = None
    if stage and start is not None and end is not None and end > start:
        festival = _within_festival(stage, start, end)
        if festival is None:
            problems.append(
                f"舞台「{stage}」在 {format_slot(start, end)} 没有可核对的有效节庆档期"
            )
        for segment in locked_segments():
            # 同一活动另报档期时，不与它自身已锁定的场次互相冲突。
            if exhibition is not None and segment.get("exhibition_id") == exhibition.get("id"):
                continue
            if segment["stage"] != stage:
                continue
            if not windows_overlap(start, end, segment["start"], segment["end"]):
                continue
            other = segment["exhibition_name"] or f"排期单{segment['sheet_no']}"
            message = (
                f"舞台「{stage}」时段冲突：申请的「{exhibition_name}」（{format_slot(start, end)}）"
                f"与已锁定的「{other}」（{format_slot(segment['start'], segment['end'])}）生效时段重叠"
            )
            stage_conflicts.append({
                "stage": stage,
                "other_sheet_id": segment["sheet_id"],
                "other_sheet_no": segment["sheet_no"],
                "other_exhibition_id": segment["exhibition_id"],
                "other_exhibition_name": other,
                "requested_slot": format_slot(start, end),
                "locked_slot": format_slot(segment["start"], segment["end"]),
                "message": message,
            })
            problems.append(message)

        # 同一传承人即使分属不同舞台，也不能同时上台。
        for segment in locked_segments():
            if exhibition is not None and segment.get("exhibition_id") == exhibition.get("id"):
                continue
            shared = [name for name in performers if name in segment.get("performers", [])]
            if not shared:
                continue
            if not windows_overlap(start, end, segment["start"], segment["end"]):
                continue
            other = segment["exhibition_name"] or f"排期单{segment['sheet_no']}"
            for name in shared:
                message = (
                    f"传承人「{name}」同时段冲突：申请的「{exhibition_name}」"
                    f"（{stage}，{format_slot(start, end)}）与已锁定的「{other}」"
                    f"（{segment['stage']}，{format_slot(segment['start'], segment['end'])}）"
                    f"均安排其上台"
                )
                performer_conflicts.append({
                    "performer": name,
                    "stage": stage,
                    "other_stage": segment["stage"],
                    "other_sheet_id": segment["sheet_id"],
                    "other_sheet_no": segment["sheet_no"],
                    "other_exhibition_id": segment["exhibition_id"],
                    "other_exhibition_name": other,
                    "requested_slot": format_slot(start, end),
                    "locked_slot": format_slot(segment["start"], segment["end"]),
                    "message": message,
                })
                problems.append(message)

    return {
        "eligible": not problems,
        "problems": problems,
        "stage_conflicts": stage_conflicts,
        "performer_conflicts": performer_conflicts,
        "festival_id": festival.get("id") if festival else None,
        "festival_name": festival.get("节庆名称", "") if festival else "",
        "exhibition_id": exhibition.get("id") if exhibition else None,
        "exhibition_name": exhibition_name,
        "performers": performers,
    }


def available_sheets() -> list[dict[str, Any]]:
    """统筹可继续申请或等待结果的可用排期单（不含已撤回）。"""
    return [
        sheet for sheet in store.rows(SCHEDULE_MODULE)
        if sheet.get("status") != SHEET_WITHDRAWN
    ]
