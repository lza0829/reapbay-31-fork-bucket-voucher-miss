import React, {useCallback, useEffect, useState} from "react";
import {取, 递} from "../api.js";
import Table from "../Table.jsx";

const 块 = {display: "grid", gap: "1rem", marginBottom: "1rem"};
const 并排 = {gridTemplateColumns: "minmax(0,1fr) minmax(0,1fr)"};

function 结果块({r}) {
  if (!r) return null;
  const 红 = r.红 === false || r.整拒 === false || r.无幽灵子 === false || r.主键相异 === false;
  return (
    <pre className="码" style={{borderColor: 红 ? "var(--bad)" : "var(--ok)"}}>
      {JSON.stringify(r, null, 2)}
    </pre>
  );
}

export default function 分叉湾() {
  const [凭证, set凭证] = useState([]);
  const [外键, set外键] = useState([]);
  const [核, set核] = useState(null);
  const [err, setErr] = useState("");
  const [r, setR] = useState(null);
  const [父号, set父号] = useState("300");
  const [子号, set子号] = useState("301");
  const [改键, set改键] = useState("");
  const [改串, set改串] = useState("隔账-被篡改");

  const reload = useCallback(async () => {
    setErr("");
    try {
      const [v, f, k] = await Promise.all([取("/分叉凭证"), 取("/外键对册"), 取("/分叉核证")]);
      set凭证(v);
      set外键(f);
      set核(k);
    } catch (e) {
      setErr(String(e.message || e));
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  const 跑 = async (path, body) => {
    setErr("");
    try {
      setR(await 递(path, body));
      await reload();
    } catch (e) {
      setR({拒绝: String(e.message || e)});
    }
  };

  const 演示 = async (path) => {
    setErr("");
    try {
      setR(await 递(path));
      await reload();
    } catch (e) {
      setR({拒绝: String(e.message || e)});
    }
  };

  return (
    <div>
      <h1 className="题">分叉湾 · 双分叉落账</h1>
      <p className="述">
        拍板口径：<b style={{color: "var(--coral)"}}>隔离键分桶臂</b>（唯一贯彻），外键对臂停用。
        分叉与隔离证据同票；退出账按隔离键分父桶/子桶，父子主键确定性不同；剪证后再退整拒；
        半截分叉无幽灵子；故意共主键必须红。
      </p>
      {err && <pre className="码">{err}</pre>}

      <div className="行">
        <input value={父号} onChange={(e) => set父号(e.target.value)} placeholder="父进程号" />
        <input value={子号} onChange={(e) => set子号(e.target.value)} placeholder="子进程号" />
        <button className="主钮" onClick={() => 跑("/双分叉", {父进程号: 父号, 子进程号: 子号, 名: "子分叉"})}>
          双分叉（同票出隔离键）
        </button>
      </div>
      <div className="行">
        <button className="次" onClick={() => 跑("/分叉/退出", {进程号: 父号, 退出码: 11})}>父退（父桶）</button>
        <button className="次" onClick={() => 跑("/分叉/退出", {进程号: 子号, 退出码: 22})}>子退（子桶）</button>
        <button className="次" onClick={() => 跑("/分叉/剪证", {隔离键: 凭证[0]?.隔离键 || ""})}>
          剪隔离证据
        </button>
        <button className="次" onClick={reload}>刷新</button>
      </div>

      <h2 className="节题">分册演示（正例 / 负例分册）</h2>
      <div className="行">
        <button className="主钮" onClick={() => 演示("/演示/分叉双退")}>正例·分叉后双退分桶</button>
        <button className="次" onClick={() => 演示("/演示/剪证再退")}>负例·剪证再退（整拒）</button>
        <button className="次" onClick={() => 演示("/演示/共主键")}>负例·故意共主键（必须红）</button>
        <button className="次" onClick={() => 演示("/演示/半截分叉")}>负例·半截无幽灵子</button>
        <button className="次" onClick={() => 演示("/演示/外键臂")}>负例·外键臂停用</button>
      </div>

      <h2 className="节题">分桶隔离券演示（分桶同票箱 / 共账缺口箱分箱）</h2>
      <div className="行">
        <button className="主钮" onClick={() => 演示("/演示/隔离分叉后再退父")}>
          隔离例·分叉后再退父（子桶无父码）
        </button>
        <button className="次" onClick={() => 演示("/演示/共账揭券后再退子")}>
          共账例·揭券后再退子（必须红）
        </button>
        <button className="次" onClick={() => 演示("/演示/交叉退出冻结")}>
          交叉退出·被退方桶停分叉后
        </button>
        <button className="次" onClick={() => 演示("/演示/腰斩回水位")}>
          腰斩券·退分叉刚成水位
        </button>
      </div>

      <div className="行">
        <input style={{minWidth: "16rem"}} value={改键} onChange={(e) => set改键(e.target.value)} placeholder="隔离键（只读，改即拒）" />
        <input value={改串} onChange={(e) => set改串(e.target.value)} placeholder="手工改字符串" />
        <button className="次" onClick={() => 跑("/分叉/改字符串", {旧键: 改键 || 凭证[0]?.隔离键 || "", 新字符串: 改串})}>
          改隔离键字符串（应拒）
        </button>
        <button
          className="次"
          onClick={() => 跑("/分叉/共主键负例", {隔离键: 凭证[0]?.隔离键 || "", 进程号: 父号, 退出码: 9})}
        >
          强写共主键负例（应红）
        </button>
      </div>

      <结果块 r={r} />

      {}
      <div style={{...块, ...并排}}>
        <section>
          <h2 className="节题">隔离键册（在册证据）</h2>
          <Table
            columns={[
              {key: "父进程号", title: "父号"},
              {key: "子进程号", title: "子号"},
              {key: "隔离键", title: "隔离键（只读）"},
              {
                key: "凭证状态",
                title: "状态",
                className: (x) => (x.凭证状态 === "在册" ? "通" : "拒"),
              },
              {key: "分叉时", title: "分叉时"},
            ]}
            rows={凭证}
            empty="无凭证（先双分叉）"
          />
        </section>
        <section>
          <h2 className="节题">外键对册（停用臂 · 仅负例）</h2>
          <Table
            columns={[
              {key: "对号", title: "对号"},
              {key: "父进程号", title: "父号"},
              {key: "子进程号", title: "子号"},
              {
                key: "臂状态",
                title: "臂状态",
                className: () => "拒",
              },
            ]}
            rows={外键}
            empty="无停用外键对"
          />
        </section>
      </div>

      {}
      <h2 className="节题">分叉页核证（父子分列 · 禁合成一行冒充父子账）</h2>
      <Table
        columns={[
          { key: "父号", title: "父号" },
          { key: "子号", title: "子号" },
          { key: "分桶指纹", title: "分桶指纹", render: (x) => x.分桶指纹 || "—" },
          {
            key: "券有无",
            title: "分桶券",
            render: (x) => (x.券有无 ? `有 ${x.券号?.slice(0, 10)}…` : "无（券空）"),
            className: (x) => (x.券有无 ? "通" : "拒"),
          },
          {
            key: "分叉徽",
            title: "分叉徽",
            render: (x) => x.分叉徽 || "—",
            className: (x) => (x.分叉徽 === "绿" ? "通" : "拒"),
          },
          {
            key: "隔离证据",
            title: "隔离证据",
            render: (x) => (x.隔离证据 ? "有" : "无"),
            className: (x) => (x.隔离证据 ? "通" : "拒"),
          },
          { key: "凭证状态", title: "凭证状态" },
          { key: "桶角色", title: "退出分桶", render: (x) => (x.桶角色.length ? x.桶角色.join(" / ") : "∅")},
          {
            key: "核对位",
            title: "核对位",
            render: (x) => String(x.核对位),
            className: (x) => (x.核对位 ? "通" : "拒"),
          },
        ]}
        rows={核?.核证行 || []}
        empty="尚无核证行"
      />

      <h2 className="节题">失败闭核对</h2>
      <Table
        columns={[
          { key: "项", title: "项" },
          {
            key: "值",
            title: "值",
            className: (x) => (x.红 ? "拒" : "通"),
          },
        ]}
        rows={
          核
            ? [
                {项: "valid（无串账）", 值: String(核.valid), 红: !核.valid},
                {项: "共主键账（须空）", 值: JSON.stringify(核.共主键账), 红: 核.共主键账.length > 0},
                {项: "合成父子行（须空）", 值: JSON.stringify(核.合成父子行), 红: 核.合成父子行.length > 0},
                {项: "幽灵子进程（须空）", 值: JSON.stringify(核.幽灵子进程), 红: 核.幽灵子进程.length > 0},
                {项: "分桶共账痕迹（父码渗子桶须空）", 值: JSON.stringify(核.分桶共账痕迹 || []), 红: (核.分桶共账痕迹 || []).length > 0},
                {项: "分桶券空册", 值: JSON.stringify(核.分桶券空册 || []), 红: (核.分桶券空册 || []).length > 0},
                {项: "券前缀（叉桶）", 值: 核.券前缀 || "—", 红: false},
                {项: "父桶行数 / 子桶行数", 值: `${核.父桶行数 ?? "—"} / ${核.子桶行数 ?? "—"}`, 红: false},
                {项: "外键对停用数", 值: String(核.外键对停用数), 红: false},
              ]
            : []
        }
      />
    </div>
  );
}
