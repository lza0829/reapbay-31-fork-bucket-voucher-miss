import os
import tempfile
import unittest

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-test-voucher-api-")

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


class 分桶券接口T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        client.post("/演示/复位")

    def test_隔离例分叉后再退父子桶无父码(self):
        r = client.post("/演示/隔离分叉后再退父")
        self.assertEqual(r.status_code, 200, r.text)
        b = r.json()
        self.assertTrue(b["子桶无父码"])
        self.assertEqual(b["分叉徽"], "绿")
        self.assertFalse(b["分桶券空"])
        self.assertTrue(b["分叉"]["券号"].startswith("叉桶-"))
        self.assertEqual(b["分叉"]["分桶指纹"], "3100|3101")

    def test_共账例揭券后再退子必须红(self):
        r = client.post("/演示/共账揭券后再退子")
        b = r.json()
        self.assertTrue(b["红"])
        self.assertTrue(b["亮分桶券空"])
        self.assertEqual(b["期望错码"], "错码分叉共账")
        self.assertTrue(b["子桶出现父码"])

    def test_交叉退出冻结邻券整拒(self):
        r = client.post("/演示/交叉退出冻结")
        b = r.json()
        self.assertTrue(b["整拒"])
        self.assertEqual(b["拒因"], "错码邻分叉券禁串")
        self.assertTrue(b["被退方桶停分叉后"])
        self.assertTrue(b["被退方仍运行"])

    def test_腰斩回水位分叉徽仍绿(self):
        r = client.post("/演示/腰斩回水位")
        b = r.json()
        self.assertTrue(b["腰斩"]["水位回分叉前"])
        self.assertTrue(b["仍绿"])
        self.assertEqual(b["腰斩"]["拒因"], "错码腰斩券退分叉刚成水位")

    def test_邻券口HTTP整拒无新桶行(self):
        client.post("/演示/复位")
        client.post("/进程树", json={"进程号": "4100", "名": "父", "父进程号": "1"})
        f = client.post("/双分叉", json={"父进程号": "4100", "子进程号": "4101", "名": "子"}).json()
        桶前 = client.get("/分桶桶", params={"桶角色": "父桶"}).json()
        # 拿本券去退子号却声称父桶 → 串券整拒（券空路径由模块级直删测试覆盖）
        r = client.post(
            "/分叉/邻券退出",
            json={"券号": f["券号"], "进程号": "4101", "桶角色": "父桶", "退出码": 1},
        )
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["detail"], "错码邻分叉券禁串")
        桶后 = client.get("/分桶桶", params={"桶角色": "父桶"}).json()
        self.assertEqual(len(桶后), len(桶前))

    def test_分桶券核证现场分列两桶(self):
        client.post("/演示/复位")
        client.post("/演示/隔离分叉后再退父")
        r = client.get("/核证/分桶券")
        b = r.json()
        self.assertIn("父桶", b)
        self.assertIn("子桶", b)
        self.assertTrue(b["valid"])
        self.assertFalse(b["分桶券空"])
        行 = b["核证"]["核证行"][0]
        for 料 in ("父号", "子号", "分桶指纹", "券有无", "分叉徽", "核对位次"):
            self.assertIn(料, 行)

    def test_分桶桶端点物理分列(self):
        client.post("/演示/复位")
        client.post("/演示/隔离分叉后再退父")
        父 = client.get("/分桶桶", params={"桶角色": "父桶"}).json()
        子 = client.get("/分桶桶", params={"桶角色": "子桶"}).json()
        self.assertTrue(any(r["父退码"] == 11 for r in 父))
        self.assertTrue(all("子退码" not in r for r in 父))
        self.assertTrue(all("父退码" not in r for r in 子))

    def test_渗码端点后核证红(self):
        client.post("/演示/复位")
        client.post("/进程树", json={"进程号": "4200", "名": "父", "父进程号": "1"})
        f = client.post("/双分叉", json={"父进程号": "4200", "子进程号": "4201", "名": "子"}).json()
        client.post("/分叉/退出", json={"进程号": "4200", "退出码": 11})
        r = client.post("/分叉/渗父码入子桶", json={"券号": f["券号"], "父退码": 11})
        self.assertEqual(r.status_code, 200)
        核 = client.get("/分叉核证").json()
        self.assertFalse(核["valid"])
        self.assertEqual(核["核证行"][0]["分叉徽"], "红")
        self.assertTrue(核["核证行"][0]["分桶券空"])


if __name__ == "__main__":
    unittest.main()
