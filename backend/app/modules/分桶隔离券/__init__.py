"""分桶隔离券 —— 分叉落成后再退闸（唯一贯彻：分桶券臂）。

硬约束（定死正确性）：
1. 分叉对外成功同票落券：券号（前缀「叉桶」）、父号、子号、分桶指纹（父号|子号）、券时，
   与父/子进程行、分叉凭证同一事务；券不落则分叉整体回滚（单点物化，禁双写）。
2. 父或子再退出：写口必须先咬到本分叉的分桶券，无券失败闭（错码分桶券空），不得共账；
   邻分叉券禁串（错码邻分叉券禁串）。
3. 退出账物理分桶：物理表名「父桶」「子桶」，分列展示，禁止别名合并、禁止单表混行；
   子桶退出码列名「子退码」，父退出码出现在子桶任一列即共账（亮分桶券空，分叉徽红）。
4. 再退消化券：父退写父桶（父退码）、子退写子桶（子退码），同桶唯一索引兜底禁双写；
   两桶齐消化后券状态转「已消化」。
5. 分叉瞬间两桶水位快照入券；交叉退出被退方桶水位冻结在分叉成功后快照；
   券已写退出未提交掐断（腰斩）→ 回滚，拉起桶水位回分叉前。
6. 分桶券前缀「叉桶」与过继边券前缀「继边」分家，错码分桶券空与过继边券空分家。
"""

from __future__ import annotations

import hashlib
import sqlite3

from app.modules.进程信号收尸 import 事务, 现在, 收尸异常

__all__ = [
    "名",
    "启用",
    "券前缀",
    "错码",
    "初始化",
    "表名",
    "桶表名",
    "算指纹",
    "落券",
    "咬券",
    "消化券",
    "凭邻券退出",
    "强渗父码入子桶",
    "模拟腰斩退出",
    "核证",
    "查现场",
    "列券",
    "列桶",
    "清分桶表",
    "演示隔离分叉后再退父",
    "演示共账揭券后再退子",
    "演示交叉退出冻结",
    "演示腰斩回水位",
]

名 = "分桶隔离券"
启用 = True
券前缀 = "叉桶"

错码 = {
    "券空": "错码分桶券空",
    "串券": "错码邻分叉券禁串",
    "腰斩": "错码腰斩券退分叉刚成水位",
    "共账": "错码分叉共账",
    "重桶": "错码同桶禁双写",
}


def 表名() -> str:
    return "分桶隔离券表"


def 桶表名(桶角色: str) -> str:
    """物理桶表名：父桶 / 子桶，禁止别名合并。"""
    if 桶角色 == "父桶":
        return "父桶"
    if 桶角色 == "子桶":
        return "子桶"
    raise 收尸异常(错码["共账"])


def 算指纹(父号: str, 子号: str) -> str:
    """分桶指纹原料 = 父号竖线子号；禁止单表混行。"""
    return f"{父号}|{子号}"


def _生券号(父号: str, 子号: str, 同票号: str) -> str:
    料 = f"{券前缀}|{父号}|{子号}|{同票号}"
    return 券前缀 + "-" + hashlib.sha256(料.encode("utf-8")).hexdigest()[:12]


def 初始化(conn: sqlite3.Connection) -> None:
    """建分桶隔离券表与物理父桶/子桶表；给旧库补列。幂等。"""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 分桶隔离券表 ("
        "券号 TEXT PRIMARY KEY, "
        "父号 TEXT NOT NULL, "
        "子号 TEXT NOT NULL, "
        "分桶指纹 TEXT NOT NULL, "
        "同票号 TEXT NOT NULL, "
        "隔离键 TEXT NOT NULL DEFAULT '', "
        "券时 TEXT NOT NULL, "
        "状态 TEXT NOT NULL DEFAULT '在册', "
        "父桶水位 INTEGER NOT NULL DEFAULT 0, "
        "子桶水位 INTEGER NOT NULL DEFAULT 0, "
        "父消化 INTEGER NOT NULL DEFAULT 0, "
        "子消化 INTEGER NOT NULL DEFAULT 0, "
        "UNIQUE(父号, 子号), "
        "UNIQUE(分桶指纹))"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 父桶 ("
        "行号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "券号 TEXT NOT NULL, "
        "分桶指纹 TEXT NOT NULL, "
        "父号 TEXT NOT NULL, "
        "父退码 INTEGER NOT NULL, "
        "账号 TEXT NOT NULL, "
        "退时 TEXT NOT NULL DEFAULT '', "
        "UNIQUE(券号), "
        "UNIQUE(分桶指纹))"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 子桶 ("
        "行号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "券号 TEXT NOT NULL, "
        "分桶指纹 TEXT NOT NULL, "
        "子号 TEXT NOT NULL, "
        "子退码 INTEGER NOT NULL, "
        "账号 TEXT NOT NULL, "
        "退时 TEXT NOT NULL DEFAULT '', "
        "UNIQUE(券号), "
        "UNIQUE(分桶指纹))"
    )
    _补列(conn)


def _补列(conn: sqlite3.Connection) -> None:
    券列 = {r["name"] for r in conn.execute("PRAGMA table_info(分桶隔离券表)").fetchall()}
    for 列, 声明 in {
        "隔离键": "TEXT NOT NULL DEFAULT ''",
        "父桶水位": "INTEGER NOT NULL DEFAULT 0",
        "子桶水位": "INTEGER NOT NULL DEFAULT 0",
        "父消化": "INTEGER NOT NULL DEFAULT 0",
        "子消化": "INTEGER NOT NULL DEFAULT 0",
    }.items():
        if 列 not in 券列:
            conn.execute(f"ALTER TABLE 分桶隔离券表 ADD COLUMN {列} {声明}")


def _桶水位(conn: sqlite3.Connection, 桶角色: str, 指纹: str) -> int:
    表 = 桶表名(桶角色)
    return conn.execute(
        f"SELECT COUNT(*) n FROM {表} WHERE 分桶指纹=?", (指纹,)
    ).fetchone()["n"]


def 落券(
    conn: sqlite3.Connection,
    *,
    父号: str,
    子号: str,
    同票号: str,
    隔离键: str,
    ts: str | None = None,
) -> dict:
    """分叉同票单点物化分桶券；须在分叉事务内调用，失败即整票回滚。"""
    指纹 = 算指纹(父号, 子号)
    if conn.execute(
        "SELECT 1 FROM 分桶隔离券表 WHERE 分桶指纹=?", (指纹,)
    ).fetchone():
        raise 收尸异常(错码["重桶"])
    券号 = _生券号(父号, 子号, 同票号)
    时 = ts or 现在()
    父水位 = _桶水位(conn, "父桶", 指纹)
    子水位 = _桶水位(conn, "子桶", 指纹)
    conn.execute(
        "INSERT INTO 分桶隔离券表 "
        "(券号,父号,子号,分桶指纹,同票号,隔离键,券时,状态,父桶水位,子桶水位,父消化,子消化) "
        "VALUES(?,?,?,?,?,?,?,'在册',?,?,0,0)",
        (券号, 父号, 子号, 指纹, 同票号, 隔离键, 时, 父水位, 子水位),
    )
    return {
        "券号": 券号,
        "父号": 父号,
        "子号": 子号,
        "分桶指纹": 指纹,
        "券时": 时,
        "父桶水位": 父水位,
        "子桶水位": 子水位,
        "状态": "在册",
    }


def 咬券(
    conn: sqlite3.Connection,
    父号: str,
    子号: str,
    隔离键: str | None = None,
) -> sqlite3.Row:
    """再退核证：必须咬到本分叉的分桶券；无券失败闭，邻券禁串。"""
    指纹 = 算指纹(父号, 子号)
    券 = conn.execute(
        "SELECT * FROM 分桶隔离券表 WHERE 分桶指纹=?", (指纹,)
    ).fetchone()
    if 券 is None:
        raise 收尸异常(错码["券空"])
    if 隔离键 is not None and 券["隔离键"] != 隔离键:
        raise 收尸异常(错码["串券"])
    return 券


def 消化券(
    conn: sqlite3.Connection,
    *,
    券号: str,
    桶角色: str,
    进程号: str,
    退出码: int,
    账号: str,
    ts: str | None = None,
) -> dict:
    """再退消化券：父退写父桶父退码，子退写子桶子退码；须在退出事务内调用。"""
    券 = conn.execute("SELECT * FROM 分桶隔离券表 WHERE 券号=?", (券号,)).fetchone()
    if 券 is None:
        raise 收尸异常(错码["券空"])
    时 = ts or 现在()
    if 桶角色 == "父桶":
        if 进程号 != 券["父号"]:
            raise 收尸异常(错码["串券"])
        if 券["父消化"]:
            raise 收尸异常(错码["重桶"])
        conn.execute(
            "INSERT INTO 父桶(券号,分桶指纹,父号,父退码,账号,退时) VALUES(?,?,?,?,?,?)",
            (券号, 券["分桶指纹"], 券["父号"], int(退出码), 账号, 时),
        )
        conn.execute("UPDATE 分桶隔离券表 SET 父消化=1 WHERE 券号=?", (券号,))
    elif 桶角色 == "子桶":
        if 进程号 != 券["子号"]:
            raise 收尸异常(错码["串券"])
        if 券["子消化"]:
            raise 收尸异常(错码["重桶"])
        conn.execute(
            "INSERT INTO 子桶(券号,分桶指纹,子号,子退码,账号,退时) VALUES(?,?,?,?,?,?)",
            (券号, 券["分桶指纹"], 券["子号"], int(退出码), 账号, 时),
        )
        conn.execute("UPDATE 分桶隔离券表 SET 子消化=1 WHERE 券号=?", (券号,))
    else:
        raise 收尸异常(错码["共账"])

    新 = conn.execute("SELECT 父消化,子消化 FROM 分桶隔离券表 WHERE 券号=?", (券号,)).fetchone()
    if 新["父消化"] and 新["子消化"]:
        conn.execute("UPDATE 分桶隔离券表 SET 状态='已消化' WHERE 券号=?", (券号,))
    return {
        "ok": True,
        "券号": 券号,
        "桶角色": 桶角色,
        "分桶指纹": 券["分桶指纹"],
        "父消化": 新["父消化"],
        "子消化": 新["子消化"],
    }


def 凭邻券退出(
    conn: sqlite3.Connection,
    券号: str,
    进程号: str,
    桶角色: str,
    退出码: int = 0,
) -> dict:
    """负例口：拿邻分叉券退本桶进程，必须串券整拒、无任何写入。"""
    券 = conn.execute("SELECT * FROM 分桶隔离券表 WHERE 券号=?", (券号,)).fetchone()
    if 券 is None:
        raise 收尸异常(错码["券空"])
    在券内 = 进程号 in (券["父号"], 券["子号"])
    if not 在券内:
        raise 收尸异常(错码["串券"])
    if 桶角色 == "父桶" and 进程号 != 券["父号"]:
        raise 收尸异常(错码["串券"])
    if 桶角色 == "子桶" and 进程号 != 券["子号"]:
        raise 收尸异常(错码["串券"])
    raise 收尸异常(错码["串券"])


def 强渗父码入子桶(conn: sqlite3.Connection, 券号: str, 父退码: int) -> dict:
    """故障注入负例：把父退出码塞进子桶子退码列——共账，核证必须红、亮分桶券空。"""
    券 = conn.execute("SELECT * FROM 分桶隔离券表 WHERE 券号=?", (券号,)).fetchone()
    if 券 is None:
        raise 收尸异常(错码["券空"])
    ts = 现在()
    with 事务(conn):
        conn.execute(
            "INSERT INTO 子桶(券号,分桶指纹,子号,子退码,账号,退时) VALUES(?,?,?,?,?,?)",
            (券号, 券["分桶指纹"], 券["子号"], int(父退码), "共账渗码-" + ts, ts),
        )
    return {"ok": True, "警告": 错码["共账"], "券号": 券号, "渗入码": int(父退码)}


def 模拟腰斩退出(conn: sqlite3.Connection, 父号: str, 子号: str, 退出码: int = 11) -> dict:
    """券已写、退出桶行未落提交即掐断：事务回滚，桶水位回分叉前快照。"""
    券 = 咬券(conn, 父号, 子号)
    快照 = 券["父桶水位"]
    try:
        with 事务(conn):
            conn.execute(
                "INSERT INTO 父桶(券号,分桶指纹,父号,父退码,账号,退时) VALUES(?,?,?,?,?,?)",
                (券["券号"], 券["分桶指纹"], 父号, int(退出码), "腰斩-" + 现在(), 现在()),
            )
            conn.execute("UPDATE 分桶隔离券表 SET 父消化=1 WHERE 券号=?", (券["券号"],))
            raise 收尸异常(错码["腰斩"])
    except 收尸异常 as e:
        if str(e) != 错码["腰斩"]:
            raise
        拒因 = str(e)
    回后水位 = _桶水位(conn, "父桶", 券["分桶指纹"])
    券回 = conn.execute(
        "SELECT 父消化,状态 FROM 分桶隔离券表 WHERE 券号=?", (券["券号"],)
    ).fetchone()
    return {
        "拒因": 拒因,
        "分叉前快照水位": 快照,
        "拉起后水位": 回后水位,
        "水位回分叉前": 回后水位 == 快照,
        "父消化回零": 券回["父消化"] == 0,
        "券状态": 券回["状态"],
    }


def _扫共账(conn: sqlite3.Connection) -> list[dict]:
    """父退出码出现在子桶任一列即共账；对称扫子码渗父桶。"""
    痕 = []
    for r in conn.execute(
        "SELECT z.分桶指纹, z.子号, z.子退码 AS 渗入码, f.父退码 AS 本桶码 "
        "FROM 子桶 z JOIN 父桶 f ON f.分桶指纹 = z.分桶指纹 "
        "WHERE z.子退码 = f.父退码"
    ).fetchall():
        痕.append({"分桶指纹": r["分桶指纹"], "方向": "父码渗子桶", "渗入码": r["渗入码"]})
    for r in conn.execute(
        "SELECT f.分桶指纹, f.父号, f.父退码 AS 渗入码, z.子退码 AS 本桶码 "
        "FROM 父桶 f JOIN 子桶 z ON z.分桶指纹 = f.分桶指纹 "
        "WHERE f.父退码 = z.子退码"
    ).fetchall():
        if not any(h["分桶指纹"] == r["分桶指纹"] and h["方向"] == "子码渗父桶" for h in 痕):
            痕.append({"分桶指纹": r["分桶指纹"], "方向": "子码渗父桶", "渗入码": r["渗入码"]})
    return 痕


def 核证(conn: sqlite3.Connection, 隔离键: str | None = None) -> dict:
    """分叉核证交回：父号、子号、分桶指纹、券有无、分叉徽、核对位次。"""
    凭证 = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM 分叉凭证 ORDER BY 分叉时, 隔离键"
        ).fetchall()
    ]
    if 隔离键:
        凭证 = [v for v in 凭证 if v["隔离键"] == 隔离键]

    共账痕 = _扫共账(conn)
    漏指纹 = {h["分桶指纹"] for h in 共账痕}
    行 = []
    for 位次, v in enumerate(凭证):
        指纹 = 算指纹(v["父进程号"], v["子进程号"])
        券 = conn.execute(
            "SELECT * FROM 分桶隔离券表 WHERE 分桶指纹=?", (指纹,)
        ).fetchone()
        父行 = [dict(r) for r in conn.execute(
            "SELECT * FROM 父桶 WHERE 分桶指纹=? ORDER BY 行号", (指纹,)
        ).fetchall()]
        子行 = [dict(r) for r in conn.execute(
            "SELECT * FROM 子桶 WHERE 分桶指纹=? ORDER BY 行号", (指纹,)
        ).fetchall()]
        券有无 = 券 is not None
        在册 = v["凭证状态"] == "在册"
        父现行 = len(父行)
        子现行 = len(子行)
        水位合规 = (
            券 is not None
            and 父现行 == 券["父桶水位"] + 券["父消化"]
            and 子现行 == 券["子桶水位"] + 券["子消化"]
        )
        串码 = 指纹 in 漏指纹
        分叉徽 = "绿" if (在册 and 券有无 and not 串码 and 水位合规) else "红"
        行.append({
            "核对位次": 位次,
            "父号": v["父进程号"],
            "子号": v["子进程号"],
            "分桶指纹": 指纹,
            "隔离键": v["隔离键"],
            "凭证状态": v["凭证状态"],
            "券有无": 券有无,
            "券号": 券["券号"] if 券 else "",
            "券状态": 券["状态"] if 券 else "",
            "分叉徽": 分叉徽,
            "父桶快照水位": 券["父桶水位"] if 券 else None,
            "子桶快照水位": 券["子桶水位"] if 券 else None,
            "父桶现行水位": 父现行,
            "子桶现行水位": 子现行,
            "父消化": 券["父消化"] if 券 else 0,
            "子消化": 券["子消化"] if 券 else 0,
            "父桶行": 父行,
            "子桶行": 子行,
            "共账痕迹": [h for h in 共账痕 if h["分桶指纹"] == 指纹],
            "分桶券空": (not 券有无) or 串码,
        })

    在册红 = [x for x in 行 if x["凭证状态"] == "在册" and x["分叉徽"] == "红"]
    valid = not 在册红 and not 共账痕
    return {
        "valid": valid,
        "口径": "分桶隔离券臂",
        "券前缀": 券前缀,
        "券数": conn.execute("SELECT COUNT(*) n FROM 分桶隔离券表").fetchone()["n"],
        "父桶行数": conn.execute("SELECT COUNT(*) n FROM 父桶").fetchone()["n"],
        "子桶行数": conn.execute("SELECT COUNT(*) n FROM 子桶").fetchone()["n"],
        "共账痕迹": 共账痕,
        "分桶券空册": [
            {"父号": x["父号"], "子号": x["子号"], "分桶指纹": x["分桶指纹"]}
            for x in 行 if x["分桶券空"]
        ],
        "核证行": 行,
        "错码": 错码,
    }


def 列券(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM 分桶隔离券表 ORDER BY 券时, 券号"
    ).fetchall()]


def 列桶(conn: sqlite3.Connection, 桶角色: str) -> list[dict]:
    表 = 桶表名(桶角色)
    return [dict(r) for r in conn.execute(
        f"SELECT * FROM {表} ORDER BY 行号"
    ).fetchall()]


def 查现场(conn, 键: str | None = None) -> dict:
    """分桶券核证现场：券册、父桶/子桶分列、券空与分叉徽同屏。

    页角「分桶券空」只跟券有无同向（在册分叉缺券即空）；
    行级「分桶券空」另含父码渗桶的共账情形（共账亮券空、分叉徽红）。
    """
    if conn is None:
        return {"证明": [], "闸口": "分叉后再退放行", "valid": False, "nn": "31",
                "kind": "fork-bucket", "分桶券空": True}
    核 = 核证(conn, 键)
    券 = 列券(conn)
    if 键:
        券 = [r for r in 券 if 键 in (r["券号"], r["分桶指纹"], r["父号"], r["子号"], r["隔离键"])]
    页角券空 = any(not x["券有无"] for x in 核["核证行"])
    return {
        "证明": 券,
        "闸口": "分叉后再退放行",
        "nn": "31",
        "kind": "fork-bucket",
        "valid": 核["valid"],
        "分桶券空": 页角券空,
        "父桶": 列桶(conn, "父桶"),
        "子桶": 列桶(conn, "子桶"),
        "核证": 核,
        "错码": 错码,
    }


def 清分桶表(conn: sqlite3.Connection) -> None:
    for t in ("父桶", "子桶", "分桶隔离券表"):
        conn.execute(f"DELETE FROM {t}")


def _备场(conn: sqlite3.Connection) -> None:
    from app.modules import 进程信号收尸, 双分叉落账

    进程信号收尸.演示复位(conn)
    双分叉落账._清分叉表(conn)
    清分桶表(conn)
    conn.commit()


def 演示隔离分叉后再退父(conn: sqlite3.Connection) -> dict:
    """隔离例路径：分叉后再退父；子桶不得出现父退出码，分叉徽绿。"""
    from app.modules import 进程信号收尸, 双分叉落账

    _备场(conn)
    进程信号收尸.登记进程(conn, "3100", "父分桶", "1")
    f = 双分叉落账.双分叉(conn, "3100", "3101", "子分桶")
    e父 = 双分叉落账.分叉退出(conn, "3100", 11)
    子桶码 = [r["子退码"] for r in 列桶(conn, "子桶")
              if r["分桶指纹"] == f["分桶指纹"]]
    父桶行 = [r for r in 列桶(conn, "父桶") if r["分桶指纹"] == f["分桶指纹"]]
    核 = 核证(conn, f["隔离键"])
    行 = 核["核证行"][0]
    return {
        "分叉": f,
        "父退": e父,
        "子桶无父码": 11 not in 子桶码,
        "父桶独吞": len(父桶行) == 1 and 父桶行[0]["父退码"] == 11,
        "被退方桶水位": {"父桶": 行["父桶现行水位"], "子桶": 行["子桶现行水位"]},
        "分叉徽": 行["分叉徽"],
        "分桶券空": 行["分桶券空"],
        "核证": 核,
    }


def 演示共账揭券后再退子(conn: sqlite3.Connection) -> dict:
    """共账例路径：揭券后强渗父码入子桶；核证红、亮分桶券空，子桶无父码断言被打破。"""
    from app.modules import 进程信号收尸, 双分叉落账

    _备场(conn)
    进程信号收尸.登记进程(conn, "3200", "父共账", "1")
    f = 双分叉落账.双分叉(conn, "3200", "3201", "子共账")
    e父 = 双分叉落账.分叉退出(conn, "3200", 11)
    渗 = 强渗父码入子桶(conn, f["券号"], 11)
    核 = 核证(conn, f["隔离键"])
    行 = 核["核证行"][0]
    子桶码 = [r["子退码"] for r in 列桶(conn, "子桶")
              if r["分桶指纹"] == f["分桶指纹"]]
    return {
        "分叉": f,
        "父退": e父,
        "渗码": 渗,
        "子桶出现父码": 11 in 子桶码,
        "期望错码": 错码["共账"],
        "分叉徽": 行["分叉徽"],
        "亮分桶券空": 行["分桶券空"],
        "红": not 核["valid"] and 行["分叉徽"] == "红",
        "核证": 核,
    }


def 演示交叉退出冻结(conn: sqlite3.Connection) -> dict:
    """交叉退出：甲券退乙桶整拒，被退方桶水位冻结在分叉成功后快照。"""
    from app.modules import 进程信号收尸, 双分叉落账

    _备场(conn)
    进程信号收尸.登记进程(conn, "3300", "父甲", "1")
    f甲 = 双分叉落账.双分叉(conn, "3300", "3301", "子甲")
    进程信号收尸.登记进程(conn, "3302", "父乙", "1")
    f乙 = 双分叉落账.双分叉(conn, "3302", "3303", "子乙")
    双分叉落账.分叉退出(conn, "3300", 11)
    拒 = None
    try:
        凭邻券退出(conn, f乙["券号"], "3301", "子桶", 22)
    except 收尸异常 as e:
        拒 = str(e)
    核 = 核证(conn, f甲["隔离键"])
    行甲 = 核["核证行"][0]
    子态 = conn.execute(
        "SELECT 态 FROM 进程树 WHERE 进程号='3301'"
    ).fetchone()["态"]
    return {
        "甲券": f甲["券号"],
        "乙券": f乙["券号"],
        "拒因": 拒,
        "期望错码": 错码["串券"],
        "整拒": 拒 == 错码["串券"],
        "被退方桶停分叉后": 行甲["子桶现行水位"] == 行甲["子桶快照水位"],
        "子桶快照水位": 行甲["子桶快照水位"],
        "子桶现行水位": 行甲["子桶现行水位"],
        "被退方仍运行": 子态 == "运行",
        "分叉徽": 行甲["分叉徽"],
        "核证": 核,
    }


def 演示腰斩回水位(conn: sqlite3.Connection) -> dict:
    """券已写退出未提交掐断：回滚拉起，桶水位回分叉刚成水位，分叉徽仍绿。"""
    from app.modules import 进程信号收尸, 双分叉落账

    _备场(conn)
    进程信号收尸.登记进程(conn, "3400", "父腰斩", "1")
    f = 双分叉落账.双分叉(conn, "3400", "3401", "子腰斩")
    r = 模拟腰斩退出(conn, "3400", "3401", 11)
    核 = 核证(conn, f["隔离键"])
    行 = 核["核证行"][0]
    return {
        "分叉": f,
        "腰斩": r,
        "分叉徽": 行["分叉徽"],
        "仍绿": 行["分叉徽"] == "绿",
        "核证": 核,
    }
