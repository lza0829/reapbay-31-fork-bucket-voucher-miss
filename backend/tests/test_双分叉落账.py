import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-test-fork-")

from app import seed
from app.db import 连接, 预置目录
from app.modules import 双分叉落账 as M
from app.modules import 进程信号收尸
from app.modules.进程信号收尸 import 收尸异常

夹具根 = 预置目录 / "双分叉落账"


class T(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    

    def test_分叉与隔离证据同票(self):
        c = 连接()
        进程信号收尸.登记进程(c, "300", "父分叉", "1")
        f = M.双分叉(c, "300", "301", "子分叉")
        
        self.assertTrue(c.execute("SELECT 1 FROM 进程树 WHERE 进程号='301'").fetchone())
        v = c.execute("SELECT * FROM 分叉凭证 WHERE 隔离键=?", (f["隔离键"],)).fetchone()
        self.assertIsNotNone(v)
        self.assertEqual(v["凭证状态"], "在册")
        
        self.assertTrue(f["隔离键"].startswith(f"隔账-父300-子301-"))
        self.assertEqual(f["凭证摘要"], v["凭证摘要"])
        c.close()

    def test_分叉后双退分桶主键相异(self):
        c = 连接()
        进程信号收尸.登记进程(c, "300", "父分叉", "1")
        f = M.双分叉(c, "300", "301", "子分叉")
        e父 = M.分叉退出(c, "300", 11)
        e子 = M.分叉退出(c, "301", 22)
        
        self.assertEqual(e父["桶角色"], "父桶")
        self.assertEqual(e子["桶角色"], "子桶")
        self.assertEqual(e父["隔离键"], f["隔离键"])
        self.assertNotEqual(e父["账号"], e子["账号"])
        rows = c.execute(
            "SELECT 桶角色, 账号, 进程号 FROM 退出账 WHERE 隔离键=? ORDER BY 桶角色",
            (f["隔离键"],),
        ).fetchall()
        self.assertEqual({r["桶角色"] for r in rows}, {"父桶", "子桶"})
        self.assertEqual(len({r["账号"] for r in rows}), 2)
        self.assertEqual({r["进程号"] for r in rows}, {"300", "301"})
        按角色 = {r["桶角色"]: r for r in rows}
        self.assertEqual(按角色["父桶"]["进程号"], "300")
        self.assertEqual(按角色["子桶"]["进程号"], "301")
        self.assertNotEqual(按角色["父桶"]["账号"], 按角色["子桶"]["账号"])
        v = M.核证(c, f["隔离键"])
        self.assertTrue(v["valid"], v)
        self.assertEqual(v["共主键账"], [])
        c.close()

    def test_父退子退同窗禁共行(self):
        c = 连接()
        进程信号收尸.登记进程(c, "320", "P", "1")
        f = M.双分叉(c, "320", "321", "C")
        M.分叉退出(c, "320", 0)
        M.分叉退出(c, "321", 0)
        
        dup = c.execute(
            "SELECT 账号 FROM 退出账 WHERE 隔离键=? GROUP BY 账号 HAVING COUNT(*)>1",
            (f["隔离键"],),
        ).fetchall()
        self.assertEqual(dup, [])
        c.close()

    def test_同桶禁双写(self):
        c = 连接()
        进程信号收尸.登记进程(c, "330", "P", "1")
        f = M.双分叉(c, "330", "331", "C")
        
        from app.modules.进程信号收尸 import 事务
        ts = M.现在()
        with self.assertRaises(收尸异常) as ctx:
            with 事务(c):
                M._写退出行(c, f["隔离键"], "父桶", "330", 0, ts, f["同票号"])
                M._写退出行(c, f["隔离键"], "父桶", "330", 7, ts, f["同票号"])
        self.assertEqual(str(ctx.exception), M.错码["重桶"])
        
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 退出账 WHERE 隔离键=?", (f["隔离键"],)).fetchone()["n"],
            0,
        )
        
        M.分叉退出(c, "330", 0)
        with self.assertRaises(收尸异常) as ctx2:
            M.分叉退出(c, "330", 7)
        self.assertEqual(str(ctx2.exception), "已是僵尸")
        c.close()

    def test_无分叉凭证拒退出(self):
        c = 连接()
        进程信号收尸.登记进程(c, "340", "裸进程", "1")
        with self.assertRaises(收尸异常) as ctx:
            M.分叉退出(c, "340", 0)
        self.assertEqual(str(ctx.exception), M.错码["无凭证"])
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"], 0)
        c.close()

    def test_只复制进程行无分账拒(self):
        c = 连接()
        进程信号收尸.登记进程(c, "800", "父", "1")
        with self.assertRaises(收尸异常) as ctx:
            M.只复制进程行(c, "800", "801")
        self.assertEqual(str(ctx.exception), M.错码["无双账"])
        self.assertIsNone(c.execute("SELECT 1 FROM 进程树 WHERE 进程号='801'").fetchone())
        c.close()

    def test_隔离键只读改字符串拒(self):
        c = 连接()
        进程信号收尸.登记进程(c, "310", "P", "1")
        f = M.双分叉(c, "310", "311", "C")
        with self.assertRaises(收尸异常) as ctx:
            M.改隔离键字符串(c, f["隔离键"], "隔账-被篡改")
        self.assertEqual(str(ctx.exception), M.错码["只读"])
        
        self.assertEqual(
            c.execute("SELECT 隔离键 FROM 分叉凭证").fetchone()["隔离键"], f["隔离键"]
        )
        c.close()

    

    def test_剪证后再退整拒(self):
        c = 连接()
        进程信号收尸.登记进程(c, "400", "父剪", "1")
        f = M.双分叉(c, "400", "401", "子剪")
        M.剪隔离证据(c, f["隔离键"])
        账前 = c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"]
        for pid in ("400", "401"):
            with self.assertRaises(收尸异常) as ctx:
                M.分叉退出(c, pid, 1)
            self.assertEqual(str(ctx.exception), M.错码["剪证再退"])
        账后 = c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"]
        self.assertEqual(账前, 账后)
        
        self.assertEqual(c.execute("SELECT 态 FROM 进程树 WHERE 进程号='400'").fetchone()["态"], "运行")
        c.close()

    

    def test_故意共主键必须红(self):
        c = 连接()
        进程信号收尸.登记进程(c, "500", "父共", "1")
        f = M.双分叉(c, "500", "501", "子共")
        M.分叉退出(c, "500", 0)
        with self.assertRaises(收尸异常) as ctx:
            M.强写共主键(c, f["隔离键"], "500", 9)
        self.assertEqual(str(ctx.exception), M.错码["共主键"])
        
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 退出账 WHERE 隔离键=?", (f["隔离键"],)).fetchone()["n"],
            1,
        )
        c.close()

    

    def test_半截分叉拉起无幽灵子(self):
        c = 连接()
        进程信号收尸.登记进程(c, "600", "父半截", "1")
        f = M.双分叉(c, "600", "601", "子半截", 模拟半截=True)
        self.assertEqual(f["凭证状态"], "半截")
        
        self.assertIsNone(c.execute("SELECT 1 FROM 进程树 WHERE 进程号='601'").fetchone())
        
        v = M.核证(c)
        self.assertEqual(v["幽灵子进程"], [])
        self.assertTrue(v["valid"])
        
        with self.assertRaises(收尸异常) as ctx:
            M.分叉退出(c, "600", 0)
        self.assertEqual(str(ctx.exception), M.错码["无凭证"])
        c.close()

    

    def test_外键对臂停用整拒(self):
        c = 连接()
        进程信号收尸.登记进程(c, "700", "父外键", "1")
        进程信号收尸.登记进程(c, "701", "子外键", "700")
        对号 = M._登记外键对(c, "700", "701")
        self.assertEqual(c.execute("SELECT 臂状态 FROM 外键对册").fetchone()["臂状态"], "停用")
        with self.assertRaises(收尸异常) as ctx:
            M.外键臂退出(c, 对号, "700", 0)
        self.assertEqual(str(ctx.exception), M.错码["外键臂"])
        
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"], 0)
        c.close()

    

    def test_夹具分册与错码固定中文(self):
        隔离键册 = json.loads((夹具根 / "隔离键册.json").read_text(encoding="utf-8"))
        外键册 = json.loads((夹具根 / "外键对册.json").read_text(encoding="utf-8"))
        self.assertTrue(any(x["册"].startswith("正例") for x in 隔离键册))
        self.assertTrue(all(x["册"].startswith("负例") for x in 外键册))
        负例码 = {x["期望错码"] for x in 外键册 if "期望错码" in x}
        for 码 in 负例码:
            self.assertIn(码, M.错码.values())
        
        for 码 in M.错码.values():
            self.assertTrue(码.startswith("错码"))


class 演示序列T(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    def test_演示分叉双退(self):
        c = 连接()
        r = M.演示分叉双退(c)
        self.assertTrue(r["主键相异"])
        self.assertTrue(r["核证"]["valid"])
        c.close()

    def test_演示剪证再退红(self):
        c = 连接()
        r = M.演示剪证再退(c)
        self.assertTrue(r["整拒"])
        self.assertTrue(r["无新账行"])
        c.close()

    def test_演示共主键红(self):
        c = 连接()
        r = M.演示共主键(c)
        self.assertTrue(r["红"])
        c.close()

    def test_演示半截无幽灵子(self):
        c = 连接()
        r = M.演示半截分叉(c)
        self.assertTrue(r["进程树无子"])
        self.assertTrue(r["无幽灵子"])
        c.close()

    def test_演示外键臂整拒(self):
        c = 连接()
        r = M.演示外键臂(c)
        self.assertTrue(r["整拒"])
        c.close()


if __name__ == "__main__":
    unittest.main()
