import React, { useCallback, useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

const 块 = { display: "grid", gap: "1rem", marginBottom: "1rem" };
const 并排 = { gridTemplateColumns: "minmax(0,1fr) minmax(0,1fr)" };

export default function 页分桶券() {
  const [现场, set现场] = useState(null);
  const [err, setErr] = useState("");
  const [r, setR] = useState(null);

  const reload = useCallback(async () => {
    setErr("");
    try {
      set现场(await 取("/核证/分桶券"));
    } catch (e) {
      setErr(String(e.message || e));
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  const 演示 = async (path) => {
    setErr("");
    try {
      setR(await 递(path));
      await reload();
    } catch (e) {
      setR({ 拒绝: String(e.message || e) });
    }
  };

  const 核 = 现场?.核证;
  const 核证行 = 核?.核证行 || [];

  return (
    <div>
      <h1 className="题">分桶券核证 · 分叉落成后再退闸</h1>
      <p className="述">
        分叉对外成功同票落券（前缀「叉桶」：父号、子号、父号|子号指纹、券时）；父或子再退出必须咬券消化，
        无券失败闭（错码分桶券空）。物理表「父桶」「子桶」分列，禁止单表混行；
        父退出码出现在子桶即共账，亮分桶券空、分叉徽红。
      </p>
      {err && <pre className="码">{err}</pre>}

      <div className="行">
        <button className="主钮" onClick={() => 演示("/演示/隔离分叉后再退父")}>
          隔离例·分叉后再退父（分桶箱）
        </button>
        <button className="次" onClick={() => 演示("/演示/共账揭券后再退子")}>
          共账例·揭券后再退子（共账箱·必须红）
        </button>
        <button className="次" onClick={() => 演示("/演示/交叉退出冻结")}>
          交叉退出·被退方桶停分叉后
        </button>
        <button className="次" onClick={() => 演示("/演示/腰斩回水位")}>
          腰斩券·退分叉刚成水位
        </button>
        <button className="次" onClick={reload}>刷新</button>
      </div>

      {r && (
        <pre className="码" style={{ borderColor: r.红 === false || r.整拒 === false ? "var(--bad)" : "var(--ok)" }}>
          {JSON.stringify(r, null, 2)}
        </pre>
      )}

      <h2 className="节题">分桶隔离券册（单点物化 · 禁双写）</h2>
      <Table
        columns={[
          { key: "券号", title: "券号（叉桶前缀）" },
          { key: "父号", title: "父号" },
          { key: "子号", title: "子号" },
          { key: "分桶指纹", title: "分桶指纹（父号|子号）" },
          { key: "券时", title: "券时" },
          {
            key: "状态",
            title: "券状态",
            className: (x) => (x.状态 === "在册" || x.状态 === "已消化" ? "通" : "拒"),
          },
          { key: "父桶水位", title: "父桶快照水位" },
          { key: "子桶水位", title: "子桶快照水位" },
          { key: "父消化", title: "父消化" },
          { key: "子消化", title: "子消化" },
        ]}
        rows={现场?.证明 || []}
        empty="无分桶券（先在分叉湾双分叉）"
      />

      <h2 className="节题">父桶 / 子桶物理分列（禁别名合并 · 禁单表混行）</h2>
      <div style={{ ...块, ...并排 }}>
        <section>
          <h3 className="节题">物理表「父桶」（退出码列：父退码）</h3>
          <Table
            columns={[
              { key: "券号", title: "券号" },
              { key: "父号", title: "父号" },
              { key: "父退码", title: "父退码" },
              { key: "账号", title: "退出账号" },
              { key: "退时", title: "退时" },
            ]}
            rows={现场?.父桶 || []}
            empty="父桶无行"
          />
        </section>
        <section>
          <h3 className="节题">物理表「子桶」（退出码列：子退码）</h3>
          <Table
            columns={[
              { key: "券号", title: "券号" },
              { key: "子号", title: "子号" },
              { key: "子退码", title: "子退码" },
              { key: "账号", title: "退出账号" },
              { key: "退时", title: "退时" },
            ]}
            rows={现场?.子桶 || []}
            empty="子桶无行（子桶无父码）"
          />
        </section>
      </div>

      <h2 className="节题">分叉核证（父号 · 子号 · 分桶指纹 · 券有无 · 分叉徽 · 核对位次）</h2>
      <Table
        columns={[
          { key: "核对位次", title: "核对位次" },
          { key: "父号", title: "父号" },
          { key: "子号", title: "子号" },
          { key: "分桶指纹", title: "分桶指纹" },
          {
            key: "券有无",
            title: "券有无",
            render: (x) => (x.券有无 ? "有" : "无（分桶券空）"),
            className: (x) => (x.券有无 ? "通" : "拒"),
          },
          {
            key: "分叉徽",
            title: "分叉徽",
            render: (x) => x.分叉徽,
            className: (x) => (x.分叉徽 === "绿" ? "通" : "拒"),
          },
          {
            key: "分桶券空",
            title: "行级券空（缺券/共账）",
            render: (x) => (x.分桶券空 ? "空" : "实"),
            className: (x) => (x.分桶券空 ? "拒" : "通"),
          },
          { key: "父桶现行水位", title: "父桶现行/快照" , render: (x) => `${x.父桶现行水位} / ${x.父桶快照水位 ?? "—"}`},
          { key: "子桶现行水位", title: "子桶现行/快照", render: (x) => `${x.子桶现行水位} / ${x.子桶快照水位 ?? "—"}` },
          { key: "券状态", title: "券状态" },
        ]}
        rows={核证行}
        empty="尚无核证行"
      />

      <h2 className="节题">失败闭核对（错码分桶券空与过继边券空分家）</h2>
      <Table
        columns={[
          { key: "项", title: "项" },
          { key: "值", title: "值", className: (x) => (x.红 ? "拒" : "通") },
        ]}
        rows={
          核
            ? [
                { 项: "valid（两桶隔离）", 值: String(核.valid), 红: !核.valid },
                { 项: "页角分桶券空（只与券有无同向）", 值: String(现场?.分桶券空), 红: 现场?.分桶券空 },
                { 项: "共账痕迹（父码渗子桶须空）", 值: JSON.stringify(核.共账痕迹), 红: 核.共账痕迹.length > 0 },
                { 项: "分桶券空册", 值: JSON.stringify(核.分桶券空册), 红: 核.分桶券空册.length > 0 },
                { 项: "券前缀（叉桶，与继边分家）", 值: 核.券前缀, 红: false },
                { 项: "父桶行数 / 子桶行数", 值: `${核.父桶行数} / ${核.子桶行数}`, 红: false },
                { 项: "错码·分桶券空", 值: 核.错码?.券空 || "", 红: false },
                { 项: "错码·邻分叉券禁串", 值: 核.错码?.串券 || "", 红: false },
                { 项: "错码·腰斩", 值: 核.错码?.腰斩 || "", 红: false },
              ]
            : []
        }
      />
    </div>
  );
}
