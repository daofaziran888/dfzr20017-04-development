"""测试配置：确保每个测试使用独立的数据库。"""
from __future__ import annotations

import os
import tempfile

import pytest

# 在所有导入之前设置，确保 store 初始化使用正确路径
tmp_db = tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False)
tmp_db.close()
os.environ["WORKBENCH_DB"] = tmp_db.name


@pytest.fixture(autouse=True)
def reset_store():
    """每个测试前重新初始化数据库。"""
    from app.store import store

    # 删除旧数据库文件
    if os.path.exists(store.path):
        os.unlink(store.path)

    # 创建新的临时数据库
    tmp = tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False)
    tmp.close()
    os.environ["WORKBENCH_DB"] = tmp.name

    # 更新store路径并重新初始化
    store.path = type(store.path)(tmp.name)
    store.__init__()
    yield
    if os.path.exists(tmp.name):
        os.unlink(tmp.name)