"""拼场排期领域测试：同档归集、资格核验、舞台/传承人冲突、锁定与进场约束。"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


STAGE = "望月台"
SLOT = ("2026-09-25 19:00", "2026-09-25 21:00")


@pytest.fixture
def client(reset_store):
    from app.main import app as fastapi_app
    return TestClient(fastapi_app)


def _apply(client, **overrides):
    values = {
        "舞台": STAGE,
        "开始时刻": SLOT[0],
        "结束时刻": SLOT[1],
        "展演活动ID": 4,
        "申请统筹": "统筹甲",
    }
    values.update(overrides)
    return client.post("/api/scheduling/sheets", json={"values": values})


def _accept(client, sheet_id):
    return client.post(f"/api/scheduling/sheets/{sheet_id}/actions", json={"action": "受理申请"})


def _lock(client, sheet_id, application_id=None):
    return client.post(
        f"/api/scheduling/sheets/{sheet_id}/actions",
        json={"action": "锁定档期", "application_id": application_id},
    )


def test_festival_slots_expose_valid_windows(client):
    data = client.get("/api/scheduling/festival-slots").json()
    moon = [s for s in data["items"] if s["festival_name"] == "中秋望月民俗会"]
    assert len(moon) == 2
    assert all(s["stage"] == STAGE for s in moon)
    assert all(s["locked"] is False for s in moon)


def test_two_applications_same_slot_share_one_sheet(client):
    first = _apply(client).json()["entry"]
    second = _apply(client, **{"展演活动ID": 5, "申请统筹": "统筹乙"}).json()["entry"]
    assert first["id"] == second["id"]
    assert len(second["申请列表"]) == 2
    assert {app["exhibition_id"] for app in second["申请列表"]} == {4, 5}

    # 同一档期只有一张可用排期单
    sheets = client.get("/api/scheduling/sheets").json()["items"]
    matching = [s for s in sheets if s["舞台"] == STAGE
                and s["开始时刻"] == SLOT[0] and s["结束时刻"] == SLOT[1]]
    assert len(matching) == 1


def test_accept_marks_both_eligible_then_single_lock_picks_winner(client):
    sheet_id = _apply(client).json()["entry"]["id"]
    _apply(client, **{"展演活动ID": 5, "申请统筹": "统筹乙"})

    accepted = _accept(client, sheet_id).json()["entry"]
    assert accepted["status"] == "可拼场"
    assert all(app["status"] == "已受理" and app["eligible"] for app in accepted["申请列表"])

    locked = _lock(client, sheet_id).json()["entry"]
    assert locked["status"] == "已锁定"
    statuses = {app["exhibition_id"]: app["status"] for app in locked["申请列表"]}
    # 一张单只锁定一次：先申请者中标，另一班标记未排上但仍可另报
    assert statuses == {4: "已排上", 5: "未排上"}

    again = _lock(client, sheet_id)
    assert again.json()["ok"] is False


def test_winner_can_plan_exhibition_loser_cannot(client):
    sheet_id = _apply(client).json()["entry"]["id"]
    _apply(client, **{"展演活动ID": 5, "申请统筹": "统筹乙"})
    _accept(client, sheet_id)
    _lock(client, sheet_id)

    winner = client.get("/api/exhibition/4").json()
    assert winner["关联排期单"] == "SCH-0001"
    assert winner["锁定档期"] == f"{SLOT[0]} 至 {SLOT[1]}"
    assert winner["锁定舞台"] == STAGE

    # 中标班次可凭锁定单策划；未排上班次无单，被拒绝且保留草稿
    assert client.post("/api/exhibition/4/actions", json={"action": "策划活动"}).json()["ok"] is True
    loser = client.post("/api/exhibition/5/actions", json={"action": "策划活动"}).json()
    assert loser["ok"] is False
    assert "拼场排期单" in loser["message"]
    assert client.get("/api/exhibition/5").json()["status"] == "草稿"


def test_planning_before_lock_is_rejected(client):
    # 甲已在准备设备进场但档期未确认，不能据此策划/进场
    result = client.post("/api/exhibition/4/actions", json={"action": "策划活动"}).json()
    assert result["ok"] is False
    assert "未确认档期" in result["message"]


def test_back_to_back_slots_can_pinchang(client):
    # 先锁定 19:00-21:00
    sheet_id = _apply(client).json()["entry"]["id"]
    _accept(client, sheet_id)
    _lock(client, sheet_id)

    # 上一场结束时刻等于下一场开始时刻（21:00），允许拼场
    adjacent = _apply(
        client, **{"展演活动ID": 5, "申请统筹": "统筹乙",
                   "开始时刻": "2026-09-25 21:00", "结束时刻": "2026-09-25 21:30"}
    ).json()["entry"]
    accepted = _accept(client, adjacent["id"]).json()["entry"]
    app = accepted["申请列表"][-1]
    assert app["eligible"] is True
    assert _lock(client, adjacent["id"]).json()["ok"] is True


def test_overlapping_stage_slot_is_rejected_with_two_named_shows(client):
    sheet_id = _apply(client).json()["entry"]["id"]
    _accept(client, sheet_id)
    _lock(client, sheet_id)

    overlap = _apply(
        client, **{"展演活动ID": 5, "申请统筹": "统筹乙",
                   "开始时刻": "2026-09-25 20:30", "结束时刻": "2026-09-25 21:30"}
    ).json()["entry"]
    accepted = _accept(client, overlap["id"]).json()["entry"]
    target = next(a for a in accepted["申请列表"] if a["exhibition_id"] == 5)
    assert target["status"] == "资格不符"
    # 冲突须指明具体两场活动
    conflict = target["stage_conflicts"][0]
    assert "中秋剪纸夜场（甲班）" in conflict["message"]
    assert "中秋皮影专场（乙班）" in conflict["message"]
    assert _lock(client, overlap["id"]).json()["ok"] is False


def test_reapplication_of_same_troupe_does_not_conflict_with_itself(client):
    # 甲先锁定 19:00-21:00，再为同一活动申请相邻档期，不应与自身冲突
    sheet_id = _apply(client).json()["entry"]["id"]
    _accept(client, sheet_id)
    _lock(client, sheet_id)

    same = _apply(
        client, **{"开始时刻": "2026-09-25 21:00", "结束时刻": "2026-09-25 21:30"}
    ).json()["entry"]
    _accept(client, same["id"])
    target = next(a for a in same["申请列表"] if a["exhibition_id"] == 4)
    assert target["eligible"] is True
    assert target["stage_conflicts"] == []


def test_same_inheritor_conflicts_across_different_stages(client):
    # 甲在望月台锁定 19:00-21:00（王桂英上台）
    sheet_id = _apply(client).json()["entry"]["id"]
    _accept(client, sheet_id)
    _lock(client, sheet_id)

    # 另一班（不同展演活动）同时段在听雨轩也安排王桂英上台
    cross = _apply(
        client, **{"舞台": "听雨轩", "展演活动ID": 5, "申请统筹": "统筹乙",
                   "上台传承人": "王桂英",
                   "开始时刻": "2026-09-25 19:30", "结束时刻": "2026-09-25 20:30"}
    ).json()["entry"]
    accepted = _accept(client, cross["id"]).json()["entry"]
    target = accepted["申请列表"][-1]
    assert target["eligible"] is False
    performer_conflict = target["performer_conflicts"][0]
    assert performer_conflict["performer"] == "王桂英"
    assert performer_conflict["stage"] == "听雨轩"
    assert performer_conflict["other_stage"] == STAGE
    assert "王桂英" in performer_conflict["message"]


def test_application_outside_festival_window_is_ineligible(client):
    result = _apply(
        client, **{"开始时刻": "2026-10-01 09:00", "结束时刻": "2026-10-01 10:00"}
    ).json()["entry"]
    target = result["申请列表"][-1]
    assert target["eligible"] is False
    assert any("没有可核对的有效节庆档期" in p for p in target["problems"])


def test_unconfirmed_member_is_ineligible(client):
    # 参与传承人使用未确认姓名（活动5是陈立本，这里改挂一个无确认资格的活动场景）
    result = _apply(client, **{"上台传承人": "民间艺人老赵", "展演活动ID": None}).json()["entry"]
    _accept(client, result["id"])
    target = result["申请列表"][-1]
    # 受理时会重新核验
    assert any("未全部取得已确认传承人资格" in p for p in target["problems"])


def test_withdrawn_sheet_disappears_from_available_list(client):
    sheet_id = _apply(client).json()["entry"]["id"]
    client.post(f"/api/scheduling/sheets/{sheet_id}/actions", json={"action": "撤回记录"})
    available = client.get("/api/scheduling/sheets").json()["items"]
    assert all(s["id"] != sheet_id for s in available)


def test_locked_slot_reflects_back_in_festival_view(client):
    sheet_id = _apply(client).json()["entry"]["id"]
    _accept(client, sheet_id)
    _lock(client, sheet_id)

    slots = client.get("/api/scheduling/festival-slots").json()["items"]
    evening = next(s for s in slots if s["start"] == "2026-09-25 14:00")
    assert evening["locked"] is True
    assert evening["occupied_by"][0]["exhibition_name"] == "中秋剪纸夜场（甲班）"


def test_generic_resource_routes_remain_compatible(client):
    # 通用资源路由不带附加载荷：登记走专用接口，动作走 /api/schedule_sheet
    created = _apply(client).json()["entry"]
    sheet_id = created["id"]

    accepted = client.post(
        f"/api/schedule_sheet/{sheet_id}/actions", json={"action": "受理申请"}
    ).json()
    assert accepted["ok"] is True

    locked = client.post(
        f"/api/schedule_sheet/{sheet_id}/actions", json={"action": "锁定档期"}
    ).json()
    assert locked["ok"] is True
    assert locked["entry"]["status"] == "已锁定"

    # 通用分页/查询与单条详情同样可用
    listing = client.get("/api/schedule_sheet").json()
    assert listing["total"] == 1
    detail = client.get(f"/api/schedule_sheet/{sheet_id}").json()
    assert detail["排期单号"] == created["排期单号"]


def test_lock_requires_accepted_and_eligible_application(client):
    # 提交一份不合格申请（无有效档期），受理后资格不符，锁定必须失败
    result = _apply(
        client, **{"开始时刻": "2026-10-01 09:00", "结束时刻": "2026-10-01 10:00"}
    ).json()["entry"]
    _accept(client, result["id"])
    response = _lock(client, result["id"]).json()
    assert response["ok"] is False
    assert "已受理且资格符合" in response["message"]
