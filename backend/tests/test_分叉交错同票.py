import os
import tempfile
import threading
import unittest

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-test-fork-race-")

from app import seed
from app.db import 连接
from app.modules import 双分叉落账 as M
from app.modules import 进程信号收尸
from app.modules.进程信号收尸 import 收尸异常


class 交错T(unittest.TestCase):
    def setUp(self):
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    def test_父子退交错仍分桶不串账(self):
        c = 连接()
        进程信号收尸.登记进程(c, "900", "父", "1")
        f = M.双分叉(c, "900", "901", "子")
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

        t1 = threading.Thread(target=退, args=("父", "900", 1))
        t2 = threading.Thread(target=退, args=("子", "901", 2))
        t1.start(); t2.start()
        t1.join(); t2.join()

        self.assertNotIn(None, 果)
        self.assertIsInstance(果["父"], dict)
        self.assertIsInstance(果["子"], dict)
        self.assertNotEqual(果["父"]["账号"], 果["子"]["账号"])

        c = 连接()
        
        dup = c.execute(
            "SELECT 账号 FROM 退出账 WHERE 隔离键=? GROUP BY 账号 HAVING COUNT(*)>1",
            (f["隔离键"],),
        ).fetchall()
        self.assertEqual(dup, [])
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 退出账 WHERE 隔离键=?", (f["隔离键"],)).fetchone()["n"],
            2,
        )
        v = M.核证(c, f["隔离键"])
        self.assertTrue(v["valid"], v)
        c.close()

    def test_同桶并发双写只活一路(self):
        c = 连接()
        进程信号收尸.登记进程(c, "910", "父", "1")
        f = M.双分叉(c, "910", "911", "子")
        c.close()

        成败 = []
        锁 = threading.Lock()

        def 退(pid):
            cc = 连接()
            try:
                M.分叉退出(cc, pid, 0)
                with 锁:
                    成败.append("成")
            except 收尸异常:
                with 锁:
                    成败.append("拒")
            finally:
                cc.close()

        ts = [threading.Thread(target=退, args=("910",)) for _ in range(5)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()

        self.assertEqual(成败.count("成"), 1)
        self.assertEqual(成败.count("拒"), 4)
        c = 连接()
        self.assertEqual(
            c.execute(
                "SELECT COUNT(*) n FROM 退出账 WHERE 隔离键=? AND 桶角色='父桶'",
                (f["隔离键"],),
            ).fetchone()["n"],
            1,
        )
        c.close()

    def test_分叉同票失败回滚无残留(self):
        c = 连接()
        进程信号收尸.登记进程(c, "920", "父", "1")
        
        进程信号收尸.登记进程(c, "921", "已在", "920")
        with self.assertRaises(收尸异常):
            M.双分叉(c, "920", "921", "撞号")
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 分叉凭证 WHERE 子进程号='921'").fetchone()["n"], 0
        )
        c.close()

    def test_半截凭证不产生幽灵收割队列(self):
        c = 连接()
        进程信号收尸.登记进程(c, "930", "父", "1")
        M.双分叉(c, "930", "931", "子", 模拟半截=True)
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 收割队列 WHERE 僵尸进程号='931'").fetchone()["n"], 0
        )
        v = M.核证(c)
        self.assertEqual(v["幽灵子进程"], [])
        c.close()


if __name__ == "__main__":
    unittest.main()
