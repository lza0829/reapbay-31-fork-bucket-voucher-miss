import json
import os
import tempfile
import threading
import unittest

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-test-voucher-")

from app import seed
from app.db import 连接, 预置目录
from app.modules import 双分叉落账 as M
from app.modules import 分桶隔离券 as V
from app.modules import 进程信号收尸
from app.modules.进程信号收尸 import 收尸异常

夹具根 = 预置目录 / "分桶隔离券"


class 分桶券T(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    def _分叉(self, 父="3100", 子="3101"):
        c = 连接()
        进程信号收尸.登记进程(c, 父, "父", "1")
        f = M.双分叉(c, 父, 子, "子")
        return c, f

    def test_分叉成功同票落券四料齐(self):
        c, f = self._分叉()
        self.assertTrue(f["券号"].startswith("叉桶-"))
        self.assertEqual(f["分桶指纹"], "3100|3101")
        券 = c.execute("SELECT * FROM 分桶隔离券表 WHERE 券号=?", (f["券号"],)).fetchone()
        self.assertIsNotNone(券)
        self.assertEqual(券["父号"], "3100")
        self.assertEqual(券["子号"], "3101")
        self.assertEqual(券["分桶指纹"], "3100|3101")
        self.assertTrue(券["券时"])
        self.assertEqual(券["状态"], "在册")
        self.assertEqual(券["父桶水位"], 0)
        self.assertEqual(券["子桶水位"], 0)
        # 单点物化：同指纹只一券
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 分桶隔离券表 WHERE 分桶指纹=?",
                      ("3100|3101",)).fetchone()["n"],
            1,
        )
        c.close()

    def test_券不落则分叉整票回滚(self):
        c = 连接()
        进程信号收尸.登记进程(c, "3120", "父", "1")
        # 先占一张同指纹券，制造落券唯一约束冲突
        with 进程信号收尸.事务(c):
            V.落券(c, 父号="3120", 子号="3121", 同票号="TK-占", 隔离键="隔账-占")
        with self.assertRaises(收尸异常):
            M.双分叉(c, "3120", "3121", "子")
        # 分叉凭证、进程行均不得残留
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 分叉凭证 WHERE 子进程号='3121'").fetchone()["n"], 0
        )
        self.assertIsNone(c.execute("SELECT 1 FROM 进程树 WHERE 进程号='3121'").fetchone())
        c.close()

    def test_无券再退失败闭错码分桶券空(self):
        c, f = self._分叉("3210", "3211")
        c.execute("DELETE FROM 分桶隔离券表 WHERE 券号=?", (f["券号"],))
        c.commit()
        账前 = c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"]
        父桶前 = c.execute("SELECT COUNT(*) n FROM 父桶").fetchone()["n"]
        with self.assertRaises(收尸异常) as ctx:
            M.分叉退出(c, "3210", 1)
        self.assertEqual(str(ctx.exception), V.错码["券空"])
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"], 账前)
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 父桶").fetchone()["n"], 父桶前)
        self.assertEqual(
            c.execute("SELECT 态 FROM 进程树 WHERE 进程号='3210'").fetchone()["态"], "运行"
        )
        c.close()

    def test_父退咬券消化写父桶(self):
        c, f = self._分叉()
        r = M.分叉退出(c, "3100", 11)
        self.assertEqual(r["券号"], f["券号"])
        self.assertEqual(r["桶角色"], "父桶")
        行 = c.execute("SELECT * FROM 父桶 WHERE 券号=?", (f["券号"],)).fetchall()
        self.assertEqual(len(行), 1)
        self.assertEqual(行[0]["父退码"], 11)
        self.assertEqual(行[0]["父号"], "3100")
        # 子桶退出码列不得出现父退出码
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 子桶 WHERE 分桶指纹=? AND 子退码=11",
                      ("3100|3101",)).fetchone()["n"],
            0,
        )
        券 = c.execute("SELECT * FROM 分桶隔离券表 WHERE 券号=?", (f["券号"],)).fetchone()
        self.assertEqual(券["父消化"], 1)
        self.assertEqual(券["子消化"], 0)
        self.assertEqual(券["状态"], "在册")
        c.close()

    def test_子退对称消化写子桶子退码列(self):
        c, f = self._分叉("3110", "3111")
        M.分叉退出(c, "3110", 11)
        r = M.分叉退出(c, "3111", 22)
        self.assertEqual(r["桶角色"], "子桶")
        子 = c.execute("SELECT * FROM 子桶 WHERE 券号=?", (f["券号"],)).fetchone()
        self.assertEqual(子["子退码"], 22)
        self.assertEqual(子["子号"], "3111")
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 父桶 WHERE 分桶指纹=? AND 父退码=22",
                      ("3110|3111",)).fetchone()["n"],
            0,
        )
        券 = c.execute("SELECT * FROM 分桶隔离券表 WHERE 券号=?", (f["券号"],)).fetchone()
        self.assertEqual(券["状态"], "已消化")
        c.close()

    def test_同桶双写失败闭只活一路(self):
        c, f = self._分叉("3130", "3131")
        ts = V.现在()
        with self.assertRaises(收尸异常) as ctx:
            with 进程信号收尸.事务(c):
                V.消化券(c, 券号=f["券号"], 桶角色="父桶", 进程号="3130",
                         退出码=1, 账号="A1", ts=ts)
                V.消化券(c, 券号=f["券号"], 桶角色="父桶", 进程号="3130",
                         退出码=2, 账号="A2", ts=ts)
        self.assertEqual(str(ctx.exception), V.错码["重桶"])
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 父桶 WHERE 券号=?", (f["券号"],)).fetchone()["n"],
            0,
        )
        c.close()

    def test_邻分叉券禁串无写入(self):
        c = 连接()
        进程信号收尸.登记进程(c, "3300", "父甲", "1")
        f甲 = M.双分叉(c, "3300", "3301", "子甲")
        进程信号收尸.登记进程(c, "3302", "父乙", "1")
        f乙 = M.双分叉(c, "3302", "3303", "子乙")
        桶前 = c.execute("SELECT COUNT(*) n FROM 子桶").fetchone()["n"]
        with self.assertRaises(收尸异常) as ctx:
            V.凭邻券退出(c, f乙["券号"], "3301", "子桶", 22)
        self.assertEqual(str(ctx.exception), V.错码["串券"])
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 子桶").fetchone()["n"], 桶前)
        c.close()

    def test_强渗父码入子桶核证红亮券空(self):
        c, f = self._分叉("3200", "3201")
        M.分叉退出(c, "3200", 11)
        V.强渗父码入子桶(c, f["券号"], 11)
        核 = V.核证(c, f["隔离键"])
        self.assertFalse(核["valid"])
        行 = 核["核证行"][0]
        self.assertEqual(行["分叉徽"], "红")
        self.assertTrue(行["分桶券空"])
        self.assertTrue(any(h["方向"] == "父码渗子桶" for h in 核["共账痕迹"]))
        # 双分叉落账核证同步见红
        核2 = M.核证(c, f["隔离键"])
        self.assertFalse(核2["valid"])
        self.assertEqual(核2["核证行"][0]["分叉徽"], "红")
        c.close()

    def test_腰斩回滚桶水位回分叉前(self):
        c, f = self._分叉("3400", "3401")
        r = V.模拟腰斩退出(c, "3400", "3401", 11)
        self.assertEqual(r["拒因"], V.错码["腰斩"])
        self.assertTrue(r["水位回分叉前"])
        self.assertTrue(r["父消化回零"])
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 父桶 WHERE 券号=?", (f["券号"],)).fetchone()["n"],
            0,
        )
        核 = V.核证(c, f["隔离键"])
        self.assertEqual(核["核证行"][0]["分叉徽"], "绿")
        c.close()

    def test_交叉退出被退方桶停分叉后快照(self):
        c = 连接()
        进程信号收尸.登记进程(c, "3300", "父甲", "1")
        f甲 = M.双分叉(c, "3300", "3301", "子甲")
        进程信号收尸.登记进程(c, "3302", "父乙", "1")
        f乙 = M.双分叉(c, "3302", "3303", "子乙")
        M.分叉退出(c, "3300", 11)
        with self.assertRaises(收尸异常):
            V.凭邻券退出(c, f乙["券号"], "3301", "子桶", 22)
        行 = V.核证(c, f甲["隔离键"])["核证行"][0]
        self.assertEqual(行["子桶现行水位"], 行["子桶快照水位"])
        self.assertEqual(行["子桶现行水位"], 0)
        self.assertEqual(
            c.execute("SELECT 态 FROM 进程树 WHERE 进程号='3301'").fetchone()["态"], "运行"
        )
        c.close()

    def test_分叉瞬间两桶水位快照入券(self):
        c = 连接()
        进程信号收尸.登记进程(c, "3500", "父", "1")
        f0 = M.双分叉(c, "3500", "3501", "子甲")
        M.分叉退出(c, "3500", 5)
        # 第二个分叉的父桶里此前已有 1 行（不同指纹），但本指纹快照仍为 0
        进程信号收尸.登记进程(c, "3502", "父二", "1")
        f1 = M.双分叉(c, "3502", "3503", "子乙")
        券1 = c.execute("SELECT * FROM 分桶隔离券表 WHERE 券号=?", (f1["券号"],)).fetchone()
        self.assertEqual(券1["父桶水位"], 0)
        self.assertEqual(券1["子桶水位"], 0)
        c.close()

    def test_物理表名分列禁别名合并(self):
        c, f = self._分叉("3600", "3601")
        M.分叉退出(c, "3600", 11)
        M.分叉退出(c, "3601", 22)
        # 两物理表各自存在、各自成行，无单表混行
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 父桶 WHERE 分桶指纹=?",
                      (f["分桶指纹"],)).fetchone()["n"], 1
        )
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 子桶 WHERE 分桶指纹=?",
                      (f["分桶指纹"],)).fetchone()["n"], 1
        )
        父列 = {r[1] for r in c.execute("PRAGMA table_info(父桶)").fetchall()}
        子列 = {r[1] for r in c.execute("PRAGMA table_info(子桶)").fetchall()}
        self.assertIn("父退码", 父列)
        self.assertIn("子退码", 子列)
        self.assertNotIn("子退码", 父列)
        self.assertNotIn("父退码", 子列)
        c.close()

    def test_券前缀与过继边券分家(self):
        from app.modules import 过继到哨兵

        self.assertEqual(V.券前缀, "叉桶")
        self.assertEqual(过继到哨兵.券前缀, "继边")
        self.assertNotEqual(V.券前缀, 过继到哨兵.券前缀)
        self.assertNotEqual(V.错码["券空"], 过继到哨兵.错码["边券空"])
        # 所有在册券号一律叉桶前缀
        c, _ = self._分叉("3700", "3701")
        坏 = c.execute(
            "SELECT COUNT(*) n FROM 分桶隔离券表 WHERE 券号 NOT LIKE '叉桶-%'"
        ).fetchone()["n"]
        self.assertEqual(坏, 0)
        c.close()

    def test_半截分叉不落券无幽灵(self):
        c = 连接()
        进程信号收尸.登记进程(c, "3800", "父", "1")
        f = M.双分叉(c, "3800", "3801", "子", 模拟半截=True)
        self.assertEqual(f["券号"], "")
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 分桶隔离券表 WHERE 父号='3800'").fetchone()["n"], 0
        )
        with self.assertRaises(收尸异常) as ctx:
            M.分叉退出(c, "3800", 0)
        self.assertEqual(str(ctx.exception), M.错码["无凭证"])
        c.close()

    def test_核证交回六料与位次(self):
        c, f = self._分叉("3900", "3901")
        M.分叉退出(c, "3900", 11)
        核 = V.核证(c, f["隔离键"])
        行 = 核["核证行"][0]
        for 料 in ("父号", "子号", "分桶指纹", "券有无", "分叉徽", "核对位次"):
            self.assertIn(料, 行)
        self.assertEqual(行["父号"], "3900")
        self.assertEqual(行["子号"], "3901")
        self.assertEqual(行["分桶指纹"], "3900|3901")
        self.assertTrue(行["券有无"])
        self.assertEqual(行["分叉徽"], "绿")
        self.assertEqual(行["核对位次"], 0)
        self.assertFalse(行["分桶券空"])
        c.close()

    def test_页角券空只与券有无同向(self):
        # 共账（父码渗子桶）：券仍在 → 页角不翻；行级券空翻、徽红
        c, f = self._分叉("3910", "3911")
        M.分叉退出(c, "3910", 11)
        V.强渗父码入子桶(c, f["券号"], 11)
        现场 = V.查现场(c, f["隔离键"])
        self.assertFalse(现场["分桶券空"])
        self.assertTrue(现场["核证"]["核证行"][0]["分桶券空"])
        self.assertEqual(现场["核证"]["核证行"][0]["分叉徽"], "红")
        c.close()

    def test_缺券时页角券空翻(self):
        c, f = self._分叉("3920", "3921")
        c.execute("DELETE FROM 分桶隔离券表 WHERE 券号=?", (f["券号"],))
        c.commit()
        现场 = V.查现场(c, f["隔离键"])
        self.assertTrue(现场["分桶券空"])
        self.assertTrue(现场["核证"]["核证行"][0]["分桶券空"])
        c.close()

    def test_演示四例全绿或按例红(self):
        c = 连接()
        r1 = V.演示隔离分叉后再退父(c)
        self.assertTrue(r1["子桶无父码"])
        self.assertEqual(r1["分叉徽"], "绿")
        r2 = V.演示共账揭券后再退子(c)
        self.assertTrue(r2["红"])
        self.assertTrue(r2["亮分桶券空"])
        r3 = V.演示交叉退出冻结(c)
        self.assertTrue(r3["整拒"])
        self.assertTrue(r3["被退方桶停分叉后"])
        r4 = V.演示腰斩回水位(c)
        self.assertTrue(r4["腰斩"]["水位回分叉前"])
        self.assertTrue(r4["仍绿"])
        c.close()

    def test_夹具分箱后缀与错码同向(self):
        分桶箱 = json.loads((夹具根 / "分桶同票箱.json").read_text(encoding="utf-8"))
        共账箱 = json.loads((夹具根 / "共账缺口箱.json").read_text(encoding="utf-8"))
        self.assertTrue(all(x["夹具后缀"] == "分桶" for x in 分桶箱))
        self.assertTrue(all(x["夹具后缀"] == "共账" for x in 共账箱))
        # 禁共用种子：两箱 PID 不重叠
        分桶pid = set()
        for x in 分桶箱:
            for k in ("父进程号", "子进程号"):
                if k in x:
                    分桶pid.add(x[k])
        共账pid = set()
        for x in 共账箱:
            for k in ("父进程号", "子进程号"):
                if k in x:
                    共账pid.add(x[k])
        self.assertEqual(分桶pid & 共账pid, set())
        for x in 共账箱:
            if "期望错码" in x:
                self.assertIn(x["期望错码"], V.错码.values())
        for x in 分桶箱:
            if "期望错码" in x:
                self.assertIn(x["期望错码"], V.错码.values())


class 并发T(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    def test_父退子退对撞双线程分键不串(self):
        c = 连接()
        进程信号收尸.登记进程(c, "9300", "父", "1")
        f = M.双分叉(c, "9300", "9301", "子")
        c.close()
        果 = {}

        def 退(角色, pid, 码):
            cc = 连接()
            try:
                果[角色] = M.分叉退出(cc, pid, 码)
            except 收尸异常 as e:
                果[角色] = e
            finally:
                cc.close()

        ts = [
            threading.Thread(target=退, args=("父", "9300", 11)),
            threading.Thread(target=退, args=("子", "9301", 22)),
        ]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertIsInstance(果["父"], dict)
        self.assertIsInstance(果["子"], dict)
        c = 连接()
        父 = c.execute("SELECT * FROM 父桶 WHERE 分桶指纹=?", (f["分桶指纹"],)).fetchall()
        子 = c.execute("SELECT * FROM 子桶 WHERE 分桶指纹=?", (f["分桶指纹"],)).fetchall()
        self.assertEqual(len(父), 1)
        self.assertEqual(len(子), 1)
        self.assertEqual(父[0]["父退码"], 11)
        self.assertEqual(子[0]["子退码"], 22)
        # 子桶无父码断言脚本口径
        渗 = c.execute(
            "SELECT COUNT(*) n FROM 子桶 WHERE 分桶指纹=? AND 子退码 IN "
            "(SELECT 父退码 FROM 父桶 WHERE 分桶指纹=?)",
            (f["分桶指纹"], f["分桶指纹"]),
        ).fetchone()["n"]
        self.assertEqual(渗, 0)
        self.assertEqual(
            c.execute("SELECT 状态 FROM 分桶隔离券表 WHERE 券号=?", (f["券号"],)).fetchone()["状态"],
            "已消化",
        )
        c.close()

    def test_同桶并发五连只成一路(self):
        c = 连接()
        进程信号收尸.登记进程(c, "9310", "父", "1")
        f = M.双分叉(c, "9310", "9311", "子")
        c.close()
        成败 = []
        锁 = threading.Lock()

        def 退():
            cc = 连接()
            try:
                M.分叉退出(cc, "9310", 0)
                with 锁:
                    成败.append("成")
            except 收尸异常:
                with 锁:
                    成败.append("拒")
            finally:
                cc.close()

        ts = [threading.Thread(target=退) for _ in range(5)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(成败.count("成"), 1)
        self.assertEqual(成败.count("拒"), 4)
        c = 连接()
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 父桶 WHERE 券号=?", (f["券号"],)).fetchone()["n"], 1
        )
        c.close()


if __name__ == "__main__":
    unittest.main()
