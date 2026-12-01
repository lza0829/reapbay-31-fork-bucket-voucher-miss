import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 收尸验() {
  const [v, setV] = useState(null);
  const [f, setF] = useState(null);
  const [err, setErr] = useState("");
  const reload = () =>
    Promise.all([取("/收尸验"), 取("/分叉核证")])
      .then(([a, b]) => {
        setV(a);
        setF(b);
      })
      .catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  const 摘要 = v
    ? [
        { 项: "valid", 值: String(v.valid) },
        { 项: "口径", 值: v.口径 },
        { 项: "僵尸数", 值: String(v.僵尸数) },
        { 项: "待收数", 值: String(v.待收数) },
      ]
    : [];
  const 幽灵 = (v?.幽灵僵尸无队 || []).map((x) => ({ 进程号: x }));
  const 多队 = (v?.队列无对应僵尸 || []).map((x) => ({ 进程号: x }));
  return (
    <div>
      <h1 className="题">收尸验</h1>
      <p className="述">
        核对僵尸态与收割队列同票：幽灵僵尸无队 / 队列无对应僵尸 → valid=false。
        分叉账另按隔离证据分桶核对：共主键/合成行/幽灵子 → 红。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>
      <h2 className="节题">校验摘要</h2>
      <Table
        columns={[
          { key: "项", title: "项" },
          {
            key: "值",
            title: "值",
            className: (r) => (r.项 === "valid" ? (r.值 === "true" ? "通" : "拒") : ""),
          },
        ]}
        rows={摘要}
        empty="尚未校验"
      />
      <h2 className="节题">幽灵僵尸无队</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={幽灵} empty="无" />
      <h2 className="节题">队列无对应僵尸</h2>
      <Table columns={[{ key: "进程号", title: "进程号" }]} rows={多队} empty="无" />

      <h2 className="节题">分叉账按隔离证据分桶（父子分列）</h2>
      <Table
        columns={[
          { key: "父号", title: "父号" },
          { key: "子号", title: "子号" },
          { key: "分桶指纹", title: "分桶指纹", render: (r) => r.分桶指纹 || "—" },
          {
            key: "券有无",
            title: "分桶券",
            render: (r) => (r.券有无 ? "有" : "无（券空）"),
            className: (r) => (r.券有无 ? "通" : "拒"),
          },
          {
            key: "分叉徽",
            title: "分叉徽",
            render: (r) => r.分叉徽 || "—",
            className: (r) => (r.分叉徽 === "绿" ? "通" : "拒"),
          },
          { key: "隔离键", title: "隔离键" },
          {
            key: "隔离证据",
            title: "隔离证据",
            render: (r) => (r.隔离证据 ? "有" : "无"),
            className: (r) => (r.隔离证据 ? "通" : "拒"),
          },
          { key: "桶角色", title: "分桶", render: (r) => (r.桶角色.length ? r.桶角色.join(" / ") : "∅") },
          {
            key: "核对位",
            title: "核对位",
            render: (r) => String(r.核对位),
            className: (r) => (r.核对位 ? "通" : "拒"),
          },
        ]}
        rows={f?.核证行 || []}
        empty="尚无分叉凭证"
      />
      <Table
        columns={[
          { key: "项", title: "项" },
          {
            key: "值",
            title: "值",
            className: (r) => (r.红 ? "拒" : "通"),
          },
        ]}
        rows={
          f
            ? [
                { 项: "分叉核证 valid", 值: String(f.valid), 红: !f.valid },
                { 项: "共主键账", 值: JSON.stringify(f.共主键账), 红: f.共主键账.length > 0 },
                { 项: "合成父子行", 值: JSON.stringify(f.合成父子行), 红: f.合成父子行.length > 0 },
                { 项: "幽灵子进程", 值: JSON.stringify(f.幽灵子进程), 红: f.幽灵子进程.length > 0 },
                { 项: "分桶共账痕迹（父码渗子桶）", 值: JSON.stringify(f.分桶共账痕迹 || []), 红: (f.分桶共账痕迹 || []).length > 0 },
                { 项: "分桶券空册", 值: JSON.stringify(f.分桶券空册 || []), 红: (f.分桶券空册 || []).length > 0 },
              ]
            : []
        }
      />
    </div>
  );
}
