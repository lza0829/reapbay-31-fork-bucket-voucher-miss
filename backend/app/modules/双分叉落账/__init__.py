"""双分叉落账 —— 口径拍板：隔离键分桶臂（唯一贯彻），外键对臂停用。

硬约束（定死正确性）：
1. 分叉与隔离证据同票：同事务内写父进程行、子进程行、隔离键凭证，缺一回滚；
2. 分叉成功后父与子必须有隔离的退出账路径：退出账主键由隔离键+桶角色派生，
   父桶（父）与子桶（子）确定性地落入不同主键，禁止共主键；
3. 共账行 / 无分叉凭证却共享退出主键即错；
4. 父退与子退交错失败闭：剪证后再退整拒；无凭证退出整拒；
5. 半截分叉无幽灵子进程：凭证已落但子未可见时，重新拉起不得冒出幽灵子；
6. 禁止只复制进程行无分账：分叉必须同票带隔离键，否则拒；
7. 隔离证据只留一路：隔离键分桶臂为唯一在册路径，外键对臂停用册仅作负例；
8. 隔离键只读：手工改字符串一律拒（错码隔离键只读改字符串拒）。
"""

from __future__ import annotations

import hashlib
import sqlite3

from app.modules.进程信号收尸 import 事务, 现在, 收尸异常

__all__ = [
    "口径名",
    "启用",
    "名",
    "错码",
    "初始化",
    "生成隔离键",
    "双分叉",
    "分叉退出",
    "剪隔离证据",
    "改隔离键字符串",
    "强写共主键",
    "只复制进程行",
    "外键臂退出",
    "核证",
    "列分叉凭证",
    "列外键对册",
    "演示分叉双退",
    "演示剪证再退",
    "演示共主键",
    "演示半截分叉",
    "演示外键臂",
]

名 = "双分叉落账"
启用 = True
口径名 = "隔离键分桶臂"


错码 = {
    "共主键": "错码分叉共账",
    "剪证再退": "错码剪证后再退整拒",
    "无凭证": "错码无分叉凭证拒退出",
    "半截幽灵": "错码半截分叉幽灵子进程",
    "只读": "错码隔离键只读改字符串拒",
    "无双账": "错码只复制进程行无分账",
    "外键臂": "错码外键对臂停用须隔离键",
    "合成行": "错码禁合成一行冒充父子账",
    "重桶": "错码同桶禁双写",
}


def 初始化(c: sqlite3.Connection) -> None:
    """建分叉凭证表（隔离键册）与停用的外键对册；给退出账补分桶列。幂等。"""
    c.execute(
        "CREATE TABLE IF NOT EXISTS 分叉凭证 ("
        "隔离键 TEXT PRIMARY KEY, "
        "父进程号 TEXT NOT NULL, "
        "子进程号 TEXT NOT NULL, "
        "凭证摘要 TEXT NOT NULL, "
        "凭证状态 TEXT NOT NULL DEFAULT '在册', "
        "同票号 TEXT NOT NULL, "
        "分叉时 TEXT NOT NULL, "
        "说明 TEXT NOT NULL DEFAULT '', "
        "UNIQUE(父进程号, 子进程号))"
    )
    
    c.execute(
        "CREATE TABLE IF NOT EXISTS 外键对册 ("
        "对号 TEXT PRIMARY KEY, "
        "父进程号 TEXT NOT NULL, "
        "子进程号 TEXT NOT NULL, "
        "父退外键 TEXT NOT NULL, "
        "子退外键 TEXT NOT NULL, "
        "臂状态 TEXT NOT NULL DEFAULT '停用', "
        "登记时 TEXT NOT NULL, "
        "说明 TEXT NOT NULL DEFAULT '')"
    )
    _补退出账列(c)


def _补退出账列(c: sqlite3.Connection) -> None:
    既有 = {r["name"] for r in c.execute("PRAGMA table_info(退出账)").fetchall()}
    新增 = {
        "隔离键": "TEXT NOT NULL DEFAULT ''",
        "桶角色": "TEXT NOT NULL DEFAULT ''",
        "同票号": "TEXT NOT NULL DEFAULT ''",
    }
    for 列, 声明 in 新增.items():
        if 列 not in 既有:
            c.execute(f"ALTER TABLE 退出账 ADD COLUMN {列} {声明}")
    
    c.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS 退出账_隔离桶 "
        "ON 退出账(隔离键, 桶角色) WHERE 隔离键 <> ''"
    )


def 生成隔离键(父进程号: str, 子进程号: str, 凭证摘要: str) -> str:
    """隔离键：中文前缀 + 父号 + 子号 + 凭证摘要 拼接。"""
    return f"隔账-父{父进程号}-子{子进程号}-{凭证摘要}"


def _摘要(父进程号: str, 子进程号: str, 同票号: str) -> str:
    料 = f"{父进程号}|{子进程号}|{同票号}"
    return hashlib.sha256(料.encode("utf-8")).hexdigest()[:12]


def _账主键(隔离键: str, 桶角色: str) -> str:
    """退出账主键按隔离键分桶：父桶/子桶确定性不同，父子绝不共主键。"""
    return f"{隔离键}::{桶角色}"


def _半键(c: sqlite3.Connection, 隔离键: str) -> bool:
    v = c.execute("SELECT 凭证状态 FROM 分叉凭证 WHERE 隔离键=?", (隔离键,)).fetchone()
    return v is not None and v["凭证状态"] == "半截"


def 双分叉(
    c: sqlite3.Connection,
    父进程号: str,
    子进程号: str,
    名: str = "分叉子",
    *,
    模拟半截: bool = False,
) -> dict:
    """分叉与隔离证据同票。模拟半截=True 时只落凭证不插子进程行（无幽灵子场景）。"""
    ts = 现在()
    同票号 = "TK-" + hashlib.sha256((ts + 子进程号).encode("utf-8")).hexdigest()[:10]
    凭证摘要 = _摘要(父进程号, 子进程号, 同票号)
    隔离键 = 生成隔离键(父进程号, 子进程号, 凭证摘要)

    父 = c.execute("SELECT 进程号,态 FROM 进程树 WHERE 进程号=?", (父进程号,)).fetchone()
    if 父 is None:
        raise 收尸异常(f"父进程 {父进程号} 不在树")
    if 父["态"] in ("僵尸", "已收"):
        raise 收尸异常(f"父进程态={父['态']} 不可分叉")
    if 子进程号 == "1":
        raise 收尸异常("哨兵进程号保留")
    if c.execute("SELECT 1 FROM 进程树 WHERE 进程号=?", (子进程号,)).fetchone():
        raise 收尸异常(f"子进程号 {子进程号} 已在树")
    if c.execute("SELECT 1 FROM 分叉凭证 WHERE 隔离键=?", (隔离键,)).fetchone():
        raise 收尸异常(错码["重桶"])

    from app.modules import 分桶隔离券

    with 事务(c):
        c.execute(
            "INSERT INTO 分叉凭证(隔离键,父进程号,子进程号,凭证摘要,凭证状态,同票号,分叉时,说明) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                隔离键,
                父进程号,
                子进程号,
                凭证摘要,
                "半截" if 模拟半截 else "在册",
                同票号,
                ts,
                "故障注入：凭证已落子未可见" if 模拟半截 else "",
            ),
        )
        if not 模拟半截:
            c.execute(
                "INSERT INTO 进程树(进程号,父进程号,名,态,信号掩码,入树时,更新时) "
                "VALUES(?,?,?,'运行','',?,?)",
                (子进程号, 父进程号, 名, ts, ts),
            )
            # 分叉对外成功同票落分桶隔离券：券不落则整票回滚（单点物化，禁双写）。
            券 = 分桶隔离券.落券(
                c,
                父号=父进程号,
                子号=子进程号,
                同票号=同票号,
                隔离键=隔离键,
                ts=ts,
            )
        else:
            券 = None
    return {
        "ok": True,
        "隔离键": 隔离键,
        "父进程号": 父进程号,
        "子进程号": 子进程号,
        "凭证摘要": 凭证摘要,
        "同票号": 同票号,
        "凭证状态": "半截" if 模拟半截 else "在册",
        "子可见": not 模拟半截,
        "分桶指纹": 分桶隔离券.算指纹(父进程号, 子进程号) if not 模拟半截 else "",
        "券号": 券["券号"] if 券 else "",
        "父桶水位": 券["父桶水位"] if 券 else None,
        "子桶水位": 券["子桶水位"] if 券 else None,
    }


def _取在册凭证(c: sqlite3.Connection, 进程号: str) -> sqlite3.Row:
    v = c.execute(
        "SELECT * FROM 分叉凭证 WHERE (父进程号=? OR 子进程号=?)",
        (进程号, 进程号),
    ).fetchone()
    if v is None:
        raise 收尸异常(错码["无凭证"])
    if v["凭证状态"] == "已剪":
        raise 收尸异常(错码["剪证再退"])
    if v["凭证状态"] != "在册":
        
        raise 收尸异常(错码["无凭证"])
    return v


def _写退出行(
    c: sqlite3.Connection,
    隔离键: str,
    桶角色: str,
    进程号: str,
    退出码: int,
    ts: str,
    同票号: str,
) -> str:
    账号 = _账主键(隔离键, 桶角色)
    
    if c.execute("SELECT 1 FROM 退出账 WHERE 账号=?", (账号,)).fetchone():
        raise 收尸异常(错码["重桶"])
    c.execute(
        "INSERT INTO 退出账(账号,进程号,退出码,退出时,说明,隔离键,桶角色,同票号) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (账号, 进程号, int(退出码), ts, f"{桶角色}分桶", 隔离键, 桶角色, 同票号),
    )
    return 账号


def 分叉退出(c: sqlite3.Connection, 进程号: str, 退出码: int = 0) -> dict:
    """分叉进程的退出：凭证在册才落账，按隔离键分桶；剪证/无凭证失败闭。"""
    ts = 现在()
    if 进程号 == "1":
        raise 收尸异常("哨兵不可退出")
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None:
        raise 收尸异常(f"进程 {进程号} 不在树")
    if p["态"] == "已收":
        raise 收尸异常("已收进程不可再退出")
    if p["态"] == "僵尸":
        raise 收尸异常("已是僵尸")

    凭 = _取在册凭证(c, 进程号)
    隔离键 = 凭["隔离键"]
    桶角色 = "父桶" if 凭["父进程号"] == 进程号 else "子桶"
    账号 = _账主键(隔离键, 桶角色)

    # 再退闸：写口先咬本分叉分桶券，无券失败闭（错码分桶券空），邻券禁串。
    from app.modules import 分桶隔离券

    券 = 分桶隔离券.咬券(c, 凭["父进程号"], 凭["子进程号"], 隔离键)

    with 事务(c):
        落账 = _写退出行(c, 隔离键, 桶角色, 进程号, 退出码, ts, 凭["同票号"])
        # 消化券：父退写父桶父退码、子退写子桶子退码，同票提交。
        消 = 分桶隔离券.消化券(
            c,
            券号=券["券号"],
            桶角色=桶角色,
            进程号=进程号,
            退出码=退出码,
            账号=落账,
            ts=ts,
        )
        c.execute(
            "UPDATE 进程树 SET 态='僵尸', 更新时=? WHERE 进程号=?",
            (ts, 进程号),
        )
        c.execute(
            "INSERT INTO 收割队列(僵尸进程号,入队时,状态) VALUES(?,?,'待收')",
            (进程号, ts),
        )

        kids = c.execute(
            "SELECT 进程号 FROM 进程树 WHERE 父进程号=? AND 态 NOT IN ('已收')",
            (进程号,),
        ).fetchall()
        for k in kids:
            c.execute(
                "UPDATE 进程树 SET 父进程号='1', 更新时=? WHERE 进程号=?",
                (ts, k["进程号"]),
            )
    return {
        "ok": True,
        "账号": 落账,
        "进程号": 进程号,
        "隔离键": 隔离键,
        "桶角色": 桶角色,
        "态": "僵尸",
        "过继数": len(kids),
        "券号": 券["券号"],
        "分桶指纹": 券["分桶指纹"],
        "券状态": 消["父消化"] and 消["子消化"] and "已消化" or "在册",
    }


def 剪隔离证据(c: sqlite3.Connection, 隔离键: str) -> dict:
    """剪掉隔离证据（在册→已剪）。此后再退整拒。"""
    v = c.execute("SELECT 凭证状态 FROM 分叉凭证 WHERE 隔离键=?", (隔离键,)).fetchone()
    if v is None:
        raise 收尸异常(错码["无凭证"])
    if v["凭证状态"] != "在册":
        raise 收尸异常(f"凭证状态={v['凭证状态']}，不可剪")
    ts = 现在()
    with 事务(c):
        c.execute(
            "UPDATE 分叉凭证 SET 凭证状态='已剪', 说明=? WHERE 隔离键=? AND 凭证状态='在册'",
            ("隔离证据已剪：再退整拒 " + ts, 隔离键),
        )
    return {"ok": True, "隔离键": 隔离键, "凭证状态": "已剪"}


def 改隔离键字符串(c: sqlite3.Connection, 旧键: str, 新字符串: str) -> dict:
    """隔离键只读：手工改字符串一律拒，不产生任何写入。"""
    if not c.execute("SELECT 1 FROM 分叉凭证 WHERE 隔离键=?", (旧键,)).fetchone():
        raise 收尸异常(错码["无凭证"])
    raise 收尸异常(错码["只读"])


def 强写共主键(c: sqlite3.Connection, 隔离键: str, 进程号: str, 退出码: int = 0) -> dict:
    """故意共主键负例：试图把第二个进程塞进已存在的桶账号，必须红（错码分叉共账）。"""
    凭 = c.execute("SELECT * FROM 分叉凭证 WHERE 隔离键=?", (隔离键,)).fetchone()
    if 凭 is None:
        raise 收尸异常(错码["无凭证"])
    桶角色 = "父桶" if 凭["父进程号"] == 进程号 else "子桶"
    ts = 现在()
    try:
        with 事务(c):
            _写退出行(c, 隔离键, 桶角色, 进程号, 退出码, ts, 凭["同票号"])
            
            raise 收尸异常(错码["共主键"])
    except sqlite3.IntegrityError as e:
        raise 收尸异常(错码["共主键"]) from e
    except 收尸异常 as e:
        
        if str(e) == 错码["重桶"]:
            raise 收尸异常(错码["共主键"]) from e
        raise


def 只复制进程行(c: sqlite3.Connection, 父进程号: str, 子进程号: str, 名: str = "裸复制") -> dict:
    """禁止只复制进程行无分账：无隔离键同票即拒，进程行不落。"""
    ts = 现在()
    父 = c.execute("SELECT 1 FROM 进程树 WHERE 进程号=?", (父进程号,)).fetchone()
    if 父 is None:
        raise 收尸异常(f"父进程 {父进程号} 不在树")
    if c.execute("SELECT 1 FROM 进程树 WHERE 进程号=?", (子进程号,)).fetchone():
        raise 收尸异常(f"子进程号 {子进程号} 已在树")
    raise 收尸异常(错码["无双账"])


def 外键臂退出(c: sqlite3.Connection, 对号: str, 进程号: str, 退出码: int = 0) -> dict:
    """外键对臂停用：只拿外键对来退、无隔离键，整拒。"""
    对 = c.execute("SELECT * FROM 外键对册 WHERE 对号=?", (对号,)).fetchone()
    if 对 is None:
        raise 收尸异常(错码["外键臂"])
    raise 收尸异常(错码["外键臂"])


def _登记外键对(c: sqlite3.Connection, 父进程号: str, 子进程号: str) -> str:
    import uuid

    ts = 现在()
    对号 = "FK-" + uuid.uuid4().hex[:10]
    with 事务(c):
        c.execute(
            "INSERT INTO 外键对册(对号,父进程号,子进程号,父退外键,子退外键,臂状态,登记时,说明) "
            "VALUES(?,?,?,?,?,'停用',?,?)",
            (
                对号,
                父进程号,
                子进程号,
                f"FK-EXIT-父{父进程号}",
                f"FK-EXIT-子{子进程号}",
                ts,
                "停用臂夹具：仅负例，退出路径不认证",
            ),
        )
    return 对号


def 核证(c: sqlite3.Connection, 隔离键: str | None = None) -> dict:
    """核证给出父号、子号、隔离证据/分桶券有无、分叉徽、核对位；含共主键/幽灵子/合成行检查。"""
    from app.modules import 分桶隔离券

    券核 = 分桶隔离券.核证(c, 隔离键)
    券行 = {x["隔离键"]: x for x in 券核["核证行"]}
    凭证 = [
        dict(r)
        for r in c.execute("SELECT * FROM 分叉凭证 ORDER BY 分叉时, 隔离键").fetchall()
    ]
    if 隔离键:
        焦点 = next((v for v in 凭证 if v["隔离键"] == 隔离键), None)
        凭证 = [焦点] if 焦点 else []

    共主键 = []
    合成行 = []
    for r in c.execute(
        "SELECT 账号, COUNT(*) n, GROUP_CONCAT(进程号) 进程们 FROM 退出账 "
        "WHERE 隔离键<>'' GROUP BY 账号 HAVING COUNT(*) > 1"
    ).fetchall():
        共主键.append({"账号": r["账号"], "进程们": r["进程们"]})
    
    for r in c.execute(
        "SELECT 账号 FROM 退出账 WHERE 桶角色 NOT IN ('父桶','子桶') AND 隔离键<>''"
    ).fetchall():
        合成行.append(r["账号"])

    幽灵子 = []
    for v in c.execute("SELECT * FROM 分叉凭证 WHERE 凭证状态='半截'").fetchall():
        在树 = c.execute("SELECT 1 FROM 进程树 WHERE 进程号=?", (v["子进程号"],)).fetchone()
        
        if 在树:
            幽灵子.append({"隔离键": v["隔离键"], "子进程号": v["子进程号"]})

    分桶 = [
        dict(r)
        for r in c.execute(
            "SELECT 隔离键, 桶角色, 账号, 进程号 FROM 退出账 "
            "WHERE 隔离键<>'' ORDER BY 隔离键, 桶角色"
        ).fetchall()
    ]
    外键停用数 = c.execute("SELECT COUNT(*) n FROM 外键对册 WHERE 臂状态='停用'").fetchone()["n"]

    行 = []
    for v in 凭证:
        桶 = [b for b in 分桶 if b["隔离键"] == v["隔离键"]]
        角色 = {b["桶角色"] for b in 桶}
        账号们 = [b["账号"] for b in 桶]
        在册 = v["凭证状态"] == "在册"

        核对位 = (
            在册
            and len(账号们) == len(set(账号们))
            and not ({"父桶", "子桶"} - 角色 if 桶 else set())
        )
        券 = 券行.get(v["隔离键"])
        券绿 = 券 is not None and 券["分叉徽"] == "绿"
        if 在册 and not 券绿:
            核对位 = False
        行.append(
            {
                "父号": v["父进程号"],
                "子号": v["子进程号"],
                "隔离键": v["隔离键"],
                "隔离证据": 在册,
                "凭证状态": v["凭证状态"],
                "桶角色": sorted(角色),
                "退出账号": 账号们,
                "核对位": bool(核对位),
                "分桶指纹": 券["分桶指纹"] if 券 else 分桶隔离券.算指纹(v["父进程号"], v["子进程号"]),
                "券有无": 券["券有无"] if 券 else False,
                "券号": 券["券号"] if 券 else "",
                "券状态": 券["券状态"] if 券 else "",
                "分叉徽": 券["分叉徽"] if 券 else "红",
                "分桶券空": (not 券["券有无"] or bool(券["共账痕迹"])) if 券 else True,
                "核对位次": 券["核对位次"] if 券 else None,
            }
        )


    在册行 = [x for x in 行 if x["隔离证据"]]
    valid = (
        not 共主键
        and not 合成行
        and not 幽灵子
        and not 券核["共账痕迹"]
        and all(x["核对位"] for x in 在册行)
    )
    return {
        "valid": valid,
        "口径": 口径名,
        "凭证数": len(凭证),
        "分桶行数": len(分桶),
        "外键对停用数": 外键停用数,
        "共主键账": 共主键,
        "合成父子行": 合成行,
        "幽灵子进程": 幽灵子,
        "分桶券口径": 券核["口径"],
        "券前缀": 券核["券前缀"],
        "券数": 券核["券数"],
        "父桶行数": 券核["父桶行数"],
        "子桶行数": 券核["子桶行数"],
        "分桶共账痕迹": 券核["共账痕迹"],
        "分桶券空册": 券核["分桶券空册"],
        "核证行": 行,
    }


def 列分叉凭证(c: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in c.execute("SELECT * FROM 分叉凭证 ORDER BY 分叉时").fetchall()]


def 列外键对册(c: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in c.execute("SELECT * FROM 外键对册 ORDER BY 登记时").fetchall()]




def _清分叉表(c: sqlite3.Connection) -> None:
    for t in ("分叉凭证", "外键对册"):
        c.execute(f"DELETE FROM {t}")


def 演示分叉双退(c: sqlite3.Connection) -> dict:
    """正例：分叉后父退、子退，断言分桶、主键不同。"""
    from app.modules import 进程信号收尸

    进程信号收尸.演示复位(c)
    _清分叉表(c)
    c.commit()
    进程信号收尸.登记进程(c, "300", "父分叉", "1")
    f = 双分叉(c, "300", "301", "子分叉")
    e父 = 分叉退出(c, "300", 11)
    e子 = 分叉退出(c, "301", 22)
    assert e父["账号"] != e子["账号"], "父子退出主键必须分桶不同"
    return {
        "分叉": f,
        "父退": e父,
        "子退": e子,
        "主键相异": e父["账号"] != e子["账号"],
        "核证": 核证(c),
    }


def 演示剪证再退(c: sqlite3.Connection) -> dict:
    """负例（选定臂收口）：剪证后再退，整拒，无新账行。"""
    from app.modules import 进程信号收尸

    进程信号收尸.演示复位(c)
    _清分叉表(c)
    c.commit()
    进程信号收尸.登记进程(c, "400", "父剪", "1")
    f = 双分叉(c, "400", "401", "子剪")
    剪隔离证据(c, f["隔离键"])
    账前 = c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"]
    拒 = None
    try:
        分叉退出(c, "400", 1)
    except 收尸异常 as e:
        拒 = str(e)
    账后 = c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"]
    return {
        "隔离键": f["隔离键"],
        "拒因": 拒,
        "期望错码": 错码["剪证再退"],
        "整拒": 拒 == 错码["剪证再退"],
        "无新账行": 账前 == 账后,
        "核证": 核证(c),
    }


def 演示共主键(c: sqlite3.Connection) -> dict:
    """故意共主键负例：必须红。"""
    from app.modules import 进程信号收尸

    进程信号收尸.演示复位(c)
    _清分叉表(c)
    c.commit()
    进程信号收尸.登记进程(c, "500", "父共", "1")
    f = 双分叉(c, "500", "501", "子共")
    分叉退出(c, "500", 0)  
    拒 = None
    try:
        强写共主键(c, f["隔离键"], "500", 9)
    except 收尸异常 as e:
        拒 = str(e)
    return {
        "隔离键": f["隔离键"],
        "拒因": 拒,
        "期望错码": 错码["共主键"],
        "红": 拒 == 错码["共主键"],
        "核证": 核证(c),
    }


def 演示半截分叉(c: sqlite3.Connection) -> dict:
    """半截分叉：凭证已落子未可见；重新拉起无幽灵子。"""
    from app.modules import 进程信号收尸

    进程信号收尸.演示复位(c)
    _清分叉表(c)
    c.commit()
    进程信号收尸.登记进程(c, "600", "父半截", "1")
    f = 双分叉(c, "600", "601", "子半截", 模拟半截=True)
    
    v = 核证(c)
    子在树 = c.execute("SELECT 1 FROM 进程树 WHERE 进程号='601'").fetchone()
    return {
        "隔离键": f["隔离键"],
        "凭证状态": f["凭证状态"],
        "子可见": f["子可见"],
        "进程树无子": 子在树 is None,
        "无幽灵子": v["valid"] and not v["幽灵子进程"],
        "核证": v,
    }


def 演示外键臂(c: sqlite3.Connection) -> dict:
    """外键对臂停用负例：登记外键对后试图凭外键退出，整拒。"""
    from app.modules import 进程信号收尸

    进程信号收尸.演示复位(c)
    _清分叉表(c)
    c.commit()
    进程信号收尸.登记进程(c, "700", "父外键", "1")
    进程信号收尸.登记进程(c, "701", "子外键", "700")
    对号 = _登记外键对(c, "700", "701")
    拒 = None
    try:
        外键臂退出(c, 对号, "700", 0)
    except 收尸异常 as e:
        拒 = str(e)
    return {
        "对号": 对号,
        "拒因": 拒,
        "期望错码": 错码["外键臂"],
        "整拒": 拒 == 错码["外键臂"],
        "核证": 核证(c),
    }

