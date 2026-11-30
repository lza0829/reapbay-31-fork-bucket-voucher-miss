"""分叉湾路由：双分叉落账的隔离键分桶臂正例与分册负例。"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import 连接
from app.modules import 双分叉落账
from app.modules.进程信号收尸 import 收尸异常

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


def _跑(fn, *a, **kw):
    c = 连接()
    try:
        return fn(c, *a, **kw)
    except 收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 分叉入(BaseModel):
    父进程号: str
    子进程号: str
    名: str = "分叉子"
    模拟半截: bool = False


class 退出入(BaseModel):
    进程号: str
    退出码: int = 0


class 剪证入(BaseModel):
    隔离键: str


class 改串入(BaseModel):
    旧键: str
    新字符串: str


class 共主键入(BaseModel):
    隔离键: str
    进程号: str
    退出码: int = 0


class 裸复制入(BaseModel):
    父进程号: str
    子进程号: str


class 外键臂入(BaseModel):
    对号: str
    进程号: str
    退出码: int = 0


@api.get("/分叉凭证")
def 列凭证():
    return _跑(双分叉落账.列分叉凭证)


@api.get("/外键对册")
def 列外键():
    return _跑(双分叉落账.列外键对册)


@api.get("/分叉核证")
def 核证(隔离键: str | None = None):
    return _跑(双分叉落账.核证, 隔离键)


@api.post("/双分叉")
def 双分叉(body: 分叉入):
    return _跑(
        双分叉落账.双分叉,
        body.父进程号,
        body.子进程号,
        body.名,
        模拟半截=body.模拟半截,
    )


@api.post("/分叉/退出")
def 分叉退出(body: 退出入):
    return _跑(双分叉落账.分叉退出, body.进程号, body.退出码)


@api.post("/分叉/剪证")
def 剪证(body: 剪证入):
    return _跑(双分叉落账.剪隔离证据, body.隔离键)


@api.post("/分叉/改字符串")
def 改字符串(body: 改串入):
    
    return _跑(双分叉落账.改隔离键字符串, body.旧键, body.新字符串)


@api.post("/分叉/共主键负例")
def 共主键负例(body: 共主键入):
    return _跑(双分叉落账.强写共主键, body.隔离键, body.进程号, body.退出码)


@api.post("/分叉/裸复制")
def 裸复制(body: 裸复制入):
    return _跑(双分叉落账.只复制进程行, body.父进程号, body.子进程号)


@api.post("/分叉/外键臂退出")
def 外键臂退出(body: 外键臂入):
    return _跑(双分叉落账.外键臂退出, body.对号, body.进程号, body.退出码)




@api.post("/演示/分叉双退")
def 演示双退():
    return _跑(双分叉落账.演示分叉双退)


@api.post("/演示/剪证再退")
def 演示剪证():
    return _跑(双分叉落账.演示剪证再退)


@api.post("/演示/共主键")
def 演示共主键():
    return _跑(双分叉落账.演示共主键)


@api.post("/演示/半截分叉")
def 演示半截():
    return _跑(双分叉落账.演示半截分叉)


@api.post("/演示/外键臂")
def 演示外键臂():
    return _跑(双分叉落账.演示外键臂)
