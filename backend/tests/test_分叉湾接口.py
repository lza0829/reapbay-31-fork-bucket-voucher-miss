import os
import tempfile
import unittest

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-test-api-")

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


class 分叉湾接口T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        client.post("/演示/复位")

    def test_正例分叉后双退分桶(self):
        r = client.post("/演示/分叉双退")
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()
        self.assertTrue(b["主键相异"])
        self.assertTrue(b["核证"]["valid"])
        self.assertEqual(b["父退"]["桶角色"], "父桶")
        self.assertEqual(b["子退"]["桶角色"], "子桶")
        
        self.assertNotEqual(b["父退"]["账号"], b["子退"]["账号"])

    def test_负例剪证再退整拒(self):
        r = client.post("/演示/剪证再退")
        self.assertEqual(r.status_code, 200)
        b = r.json()
        self.assertTrue(b["整拒"])
        self.assertTrue(b["无新账行"])
        self.assertEqual(b["拒因"], "错码剪证后再退整拒")

    def test_负例共主键必须红(self):
        r = client.post("/演示/共主键")
        b = r.json()
        self.assertTrue(b["红"])
        self.assertEqual(b["拒因"], "错码分叉共账")

    def test_负例半截无幽灵子(self):
        r = client.post("/演示/半截分叉")
        b = r.json()
        self.assertTrue(b["进程树无子"])
        self.assertTrue(b["无幽灵子"])

    def test_负例外键臂停用整拒(self):
        r = client.post("/演示/外键臂")
        b = r.json()
        self.assertTrue(b["整拒"])
        self.assertEqual(b["拒因"], "错码外键对臂停用须隔离键")

    def test_隔离键只读改字符串拒_HTTP(self):
        client.post("/演示/分叉双退")
        凭证 = client.get("/分叉凭证").json()
        键 = 凭证[0]["隔离键"]
        r = client.post("/分叉/改字符串", json={"旧键": 键, "新字符串": "隔账-被篡改"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["detail"], "错码隔离键只读改字符串拒")

    def test_无凭证退出拒_HTTP(self):
        client.post("/演示/复位")
        client.post("/进程树", json={"进程号": "777", "名": "裸", "父进程号": "1"})
        r = client.post("/分叉/退出", json={"进程号": "777", "退出码": 0})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["detail"], "错码无分叉凭证拒退出")

    def test_裸复制拒_HTTP(self):
        client.post("/演示/复位")
        client.post("/进程树", json={"进程号": "800", "名": "父", "父进程号": "1"})
        r = client.post("/分叉/裸复制", json={"父进程号": "800", "子进程号": "801"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["detail"], "错码只复制进程行无分账")

    def test_核证含父子号与核对位(self):
        client.post("/演示/分叉双退")
        r = client.get("/分叉核证")
        b = r.json()
        self.assertTrue(b["valid"])
        行 = b["核证行"][0]
        self.assertEqual(行["父号"], "300")
        self.assertEqual(行["子号"], "301")
        self.assertTrue(行["隔离证据"])
        self.assertTrue(行["核对位"])
        self.assertEqual(set(行["桶角色"]), {"父桶", "子桶"})


if __name__ == "__main__":
    unittest.main()
