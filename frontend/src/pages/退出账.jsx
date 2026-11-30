import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

export default function 退出账() {
  const [rows, setRows] = useState([]);
  const [pid, setPid] = useState("10");
  const [err, setErr] = useState("");
  const reload = () => 取("/退出账").then(setRows).catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  return (
    <div>
      <h1 className="题">退出账</h1>
      <p className="述">
        标记退出同票写入退出账，进程态切僵尸并入收割队列。
        分叉进程走「分叉湾」按隔离键分桶：父桶/子桶各一行，禁共主键、禁合成一行。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="进程号" />
        <button className="主钮" onClick={() => 递("/退出账/标记", { 进程号: pid, 退出码: 0 }).then(reload)}>
          标记退出
        </button>
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>
      <Table
        columns={[
          { key: "账号", title: "账号（分桶主键）" },
          { key: "进程号", title: "进程号" },
          { key: "退出码", title: "退出码" },
          {
            key: "桶角色",
            title: "桶角色",
            render: (r) => r.桶角色 || "普通账",
            className: (r) => (r.桶角色 === "父桶" ? "跑" : r.桶角色 === "子桶" ? "僵" : ""),
          },
          { key: "隔离键", title: "隔离键", render: (r) => r.隔离键 || "—" },
          { key: "退出时", title: "退出时" },
        ]}
        rows={rows}
      />
    </div>
  );
}
