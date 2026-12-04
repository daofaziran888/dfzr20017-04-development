"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。"""
from __future__ import annotations

from app.routers import resource, business, scheduling

# 拼场排期含 /api/scheduling 固定前缀，需在通配资源路由之前注册。
ROUTERS = [business, scheduling, resource]
