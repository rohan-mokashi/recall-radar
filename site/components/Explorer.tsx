"use client";

import { useMemo, useState } from "react";
import Timeline from "./Timeline";
import {
  AIRBAG_MAKERS, OWN_RECALL, type Data, type Recall,
  fmtDate, fmtLead, fmtNum,
} from "@/lib/types";

const PAGE = 25;

export default function Explorer({ data }: { data: Data }) {
  const [supplier, setSupplier] = useState("ARC Automotive");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [shown, setShown] = useState(PAGE);

  const suppliers = useMemo(() => data.suppliers.filter((s) => AIRBAG_MAKERS.has(s.name)), [data]);
  const others = useMemo(() => data.suppliers.filter((s) => !AIRBAG_MAKERS.has(s.name)), [data]);

  const q = query.trim().toLowerCase().replace(/\s+/g, " ");
  const matches = useMemo(() => {
    const pool = q ? data.recalls : data.recalls.filter((r) => r.supplier === supplier);
    if (!q) return [...pool].reverse();
    return pool.filter((r) =>
      [r.id, r.campno, r.carmaker, r.filer, r.supplier, r.supplierAsWritten, ...r.makes, ...r.models]
        .join(" | ").toLowerCase().includes(q.replace("-", "")) ||
      r.id.toLowerCase().includes(q)).reverse();
  }, [data, q, supplier]);

  const sel = selected ? data.recalls.find((r) => r.id === selected) ?? null : null;
  const supRecalls = data.recalls.filter((r) => r.supplier === supplier);
  const supInfo = data.suppliers.find((s) => s.name === supplier);

  const pick = (id: string) => {
    setSelected(id);
    const r = data.recalls.find((x) => x.id === id);
    if (r) setSupplier(r.supplier);
    requestAnimationFrame(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
  };

  return (
    <div className="card">
      <h2>Explore by supplier</h2>
      <p className="muted small">Pick an airbag supplier to see every recall that names it, or search by recall number, carmaker or model.</p>
      <div className="chips" role="group" aria-label="Supplier">
        {suppliers.map((s) => (
          <button key={s.name} className="chip" aria-pressed={supplier === s.name}
            onClick={() => { setSupplier(s.name); setQuery(""); setShown(PAGE); setSelected(null); }}>
            {s.name}<span className="n">{s.recalls}</span>
          </button>
        ))}
      </div>

      {supInfo && !q && (
        <>
          <p className="small" style={{ margin: "14px 0 0" }}>
            <strong>{supplier}</strong> is named in {supInfo.recalls} recalls
            {supInfo.carmakers > 0 && <> across {supInfo.carmakers} carmaker{supInfo.carmakers > 1 ? "s" : ""}</>},
            covering {fmtNum(supInfo.units)} vehicles, from {fmtDate(supInfo.firstDate)} to {fmtDate(supInfo.lastDate)}.
          </p>
          <Timeline supplier={supplier} recalls={supRecalls} onSelect={pick} />
          {supInfo.exposure.length > 1 && (
            <div className="table-wrap" style={{ marginTop: 18 }}>
              <table>
                <caption className="viz-title" style={{ textAlign: "left", paddingBottom: 6 }}>
                  When each carmaker first recalled {supplier} parts, and the earlier public signal
                </caption>
                <thead>
                  <tr>
                    <th>Carmaker</th><th>First recall naming {supplier}</th>
                    <th>Earlier public recall naming {supplier}</th><th className="num">Warning time</th>
                  </tr>
                </thead>
                <tbody>
                  {supInfo.exposure.map((e) => (
                    <tr key={e.carmaker} onClick={() => pick(e.firstRecall)}>
                      <td>{e.carmaker}</td>
                      <td>{e.firstRecall} · {fmtDate(e.firstDate)}</td>
                      <td>{e.earlierSignal ? `${e.earlierSignal} (${e.earlierSignalBy === OWN_RECALL ? `${supplier}'s own recall` : e.earlierSignalBy})` : "None: first to recall"}</td>
                      <td className="num">{e.leadDays != null ? fmtLead(e.leadDays) : "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      <div className="controls">
        <input type="search" value={query} placeholder="Search all recalls: 23V-334, Traverse, BMW, Joyson…"
          aria-label="Search recalls" onChange={(e) => { setQuery(e.target.value); setShown(PAGE); }} />
      </div>

      <div className="table-wrap">
        <table>
          <caption className="viz-title" style={{ textAlign: "left", paddingBottom: 6 }}>
            {q ? `${matches.length} recall${matches.length === 1 ? "" : "s"} matching “${query.trim()}”` : `All ${matches.length} recalls naming ${supplier}, newest first`}
          </caption>
          <thead>
            <tr><th>Recall</th><th>Date</th><th>Carmaker</th><th>Vehicles</th><th className="num">Units</th><th>Supplier</th></tr>
          </thead>
          <tbody>
            {matches.slice(0, shown).map((r) => (
              <tr key={r.id} className={r.id === selected ? "selected" : ""} onClick={() => pick(r.id)}>
                <td><a href={`#${r.id}`} onClick={(e) => { e.preventDefault(); pick(r.id); }}>{r.id}</a></td>
                <td style={{ whiteSpace: "nowrap" }}>{fmtDate(r.date)}</td>
                <td>{r.carmaker === OWN_RECALL ? `${r.supplier} (own recall)` : r.carmaker}</td>
                <td className="muted">{r.models.slice(0, 2).join("; ")}{r.models.length > 2 ? ` +${r.models.length - 2}` : ""}</td>
                <td className="num">{fmtNum(r.units)}</td>
                <td>{r.supplier}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {matches.length > shown && (
        <p><button className="chip" onClick={() => setShown(shown + PAGE * 4)}>Show more ({matches.length - shown} left)</button></p>
      )}

      {sel && <Detail recall={sel} data={data} onPick={pick} />}

      {others.length > 0 && (
        <p className="muted small" style={{ marginTop: 18 }}>
          A few reports list a party that is not an airbag maker in the supplier field (a plant, repairer,
          or consultant): {others.map((o) => o.name).join(", ")}. They are kept in the data as written and left out of the supplier list above.
        </p>
      )}
    </div>
  );
}

function Detail({ recall: r, data, onPick }: { recall: Recall; data: Data; onPick: (id: string) => void }) {
  const others = data.recalls
    .filter((x) => x.supplier === r.supplier && x.carmaker !== r.carmaker && x.carmaker !== OWN_RECALL)
    .reduce<Record<string, Recall[]>>((acc, x) => ((acc[x.carmaker] ??= []).push(x), acc), {});
  const before = Object.entries(others).filter(([, xs]) => xs[0].date < r.date);
  const after = Object.entries(others).filter(([, xs]) => xs[0].date >= r.date);
  const isMaker = AIRBAG_MAKERS.has(r.supplier);

  return (
    <div className="detail card" id="detail" style={{ background: "var(--page)" }}>
      <h3>Recall {r.id} · {r.carmaker === OWN_RECALL ? `${r.supplier} (own recall)` : r.carmaker}</h3>
      <dl>
        <dt>Reported to NHTSA</dt><dd>{fmtDate(r.date)}</dd>
        <dt>Vehicles</dt><dd>{r.models.join("; ") || "–"} ({fmtNum(r.units)} units)</dd>
        <dt>Component</dt><dd>{r.component || "–"}</dd>
        <dt>Supplier</dt>
        <dd>
          {r.supplier}{r.tier && <span className="badge">{r.tier}</span>}
          {r.supplierAsWritten && r.supplierAsWritten !== r.supplier && <span className="muted"> (written as “{r.supplierAsWritten}”)</span>}
          {!isMaker && <div className="muted small">Not an airbag maker: listed in the report's supplier field.</div>}
        </dd>
        <dt>How we know</dt>
        <dd>
          {r.source}
          {r.reportUrl && <> · <a href={r.reportUrl} target="_blank" rel="noopener noreferrer">{r.reportFile}</a></>}
          {" · "}<a href={r.nhtsaUrl} target="_blank" rel="noopener noreferrer">NHTSA recall page</a>
        </dd>
        {r.investigations.length > 0 && (<><dt>NHTSA investigations</dt><dd>{r.investigations.join(", ")}</dd></>)}
        {isMaker && (
          <>
            <dt>Exposure: earlier</dt>
            <dd>
              {before.length ? before.map(([cm, xs]) => (
                <div key={cm}>{cm}: <a href="#detail" onClick={(e) => { e.preventDefault(); onPick(xs[0].id); }}>{xs[0].id}</a> ({fmtDate(xs[0].date)}){xs.length > 1 ? ` and ${xs.length - 1} more` : ""}</div>
              )) : <span className="muted">No other carmaker had recalled {r.supplier} parts before this.</span>}
            </dd>
            <dt>Exposure: later</dt>
            <dd>
              {after.length ? after.map(([cm, xs]) => (
                <div key={cm}>{cm}: <a href="#detail" onClick={(e) => { e.preventDefault(); onPick(xs[0].id); }}>{xs[0].id}</a> ({fmtDate(xs[0].date)}){xs.length > 1 ? ` and ${xs.length - 1} more` : ""}</div>
              )) : <span className="muted">No other carmaker recalled {r.supplier} parts after this, in this data.</span>}
            </dd>
          </>
        )}
      </dl>
    </div>
  );
}
