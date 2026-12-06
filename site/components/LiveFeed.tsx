"use client";

import { useEffect, useState } from "react";
import { FEED_URL, type Feed, type FeedMatch, fmtDate, fmtNum } from "@/lib/types";

const FIRST = 6;

/** Latest supplier matches and recalls read by the daily agent. Starts from the
 *  copy built into the site, then loads the newest file from GitHub. */
export default function LiveFeed({ snapshot }: { snapshot: Feed }) {
  const [feed, setFeed] = useState<Feed>(snapshot);
  const [bigOnly, setBigOnly] = useState(false);
  const [shown, setShown] = useState(FIRST);
  const [shownLatest, setShownLatest] = useState(10);

  useEffect(() => {
    let live = true;
    fetch(FEED_URL, { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((f: Feed | null) => {
        if (live && f && f.generated >= snapshot.generated && Array.isArray(f.matches)) setFeed(f);
      })
      .catch(() => {}); // keep the built-in copy
    return () => { live = false; };
  }, [snapshot]);

  const c = feed.counts;
  const matches = bigOnly ? feed.matches.filter((m) => m.alerted) : feed.matches;

  return (
    <div className="card live">
      <div className="live-head">
        <div>
          <p className="eyebrow live-eyebrow"><span className="dot" aria-hidden="true" />Updated daily</p>
          <h2 id="live">Live supplier watch</h2>
        </div>
        <p className="muted small live-updated">Last checked {fmtDate(feed.generated)}</p>
      </div>
      <p className="muted" style={{ margin: "4px 0 0", maxWidth: 760 }}>
        Every new US vehicle recall is checked each day. When its report names a supplier that another
        carmaker has already recalled for the same kind of part, it appears below, with links to both
        reports.
      </p>

      <div className="stats live-stats">
        <div className="stat"><div className="value">{fmtNum(c.recallsChecked)}</div><div className="label">vehicle recalls read since Jan 2023</div></div>
        <div className="stat"><div className="value">{Math.round((100 * c.supplierNamed) / Math.max(c.recallsChecked, 1))}%</div><div className="label">name their supplier</div></div>
        <div className="stat"><div className="value">{fmtNum(c.sharedSuppliers)}</div><div className="label">suppliers recalled by two or more carmakers</div></div>
        <div className="stat"><div className="value">{fmtNum(c.matchesLastYear)}</div><div className="label">same-part matches in the last 12 months</div></div>
      </div>

      <div className="live-sub">
        <h3>Latest supplier matches</h3>
        <div className="chips" role="group" aria-label="Recall size">
          <button className="chip" aria-pressed={!bigOnly} onClick={() => { setBigOnly(false); setShown(FIRST); }}>
            All<span className="n">{feed.matches.length}</span>
          </button>
          <button className="chip" aria-pressed={bigOnly} onClick={() => { setBigOnly(true); setShown(FIRST); }}>
            {fmtNum(feed.minAlertUnits)}+ vehicles<span className="n">{feed.matches.filter((m) => m.alerted).length}</span>
          </button>
        </div>
      </div>

      <ol className="matches">
        {matches.slice(0, shown).map((m) => <Match key={m.campno + m.supplier} m={m} minUnits={feed.minAlertUnits} />)}
      </ol>
      {matches.length > shown && (
        <button className="chip more" onClick={() => setShown(shown + 10)}>Show more matches</button>
      )}

      <div className="live-sub" style={{ marginTop: 28 }}>
        <h3>Latest recalls read</h3>
      </div>
      <div className="table-wrap">
        <table className="latest">
          <thead>
            <tr><th>Filed</th><th>Recall</th><th>Carmaker</th><th>Supplier named</th><th>Part</th><th className="num">Vehicles</th></tr>
          </thead>
          <tbody>
            {feed.latest.slice(0, shownLatest).map((r) => (
              <tr key={r.campno + r.supplier}>
                <td className="nowrap">{fmtDate(r.date)}</td>
                <td className="nowrap"><a href={r.nhtsaUrl} target="_blank" rel="noopener noreferrer">{r.id}</a></td>
                <td>{r.carmaker}</td>
                <td>
                  {r.inHouse ? <span className="muted">Made in-house</span> : r.supplier}
                  <span className="cite-inline"> · <a href={r.reportUrl} target="_blank" rel="noopener noreferrer">report</a></span>
                </td>
                <td className="part">{r.part}</td>
                <td className="num">{fmtNum(r.units)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {feed.latest.length > shownLatest && (
        <button className="chip more" onClick={() => setShownLatest(shownLatest + 15)}>Show more recalls</button>
      )}
      <p className="caveat">
        <strong>Read with care:</strong> a shared supplier is a reason to check, not proof of the same defect.
        &ldquo;Same kind of part&rdquo; means the same NHTSA component group or a shared word in the part name.
        About a quarter of reports leave the supplier blank, so some matches are missed.
      </p>
    </div>
  );
}

function Match({ m, minUnits }: { m: FeedMatch; minUnits: number }) {
  return (
    <li className="match">
      <div className="match-top">
        <span className="match-date">{fmtDate(m.date)}</span>
        {m.alerted ? <span className="badge strong-badge">Alert</span> : <span className="badge">Under {fmtNum(minUnits)} vehicles</span>}
      </div>
      <p className="match-title">
        <strong>{m.supplier}</strong> · {m.carmaker}{" "}
        <a href={m.nhtsaUrl} target="_blank" rel="noopener noreferrer">{m.id}</a>
      </p>
      <p className="small muted" style={{ margin: "2px 0 0" }}>
        {m.part} · {fmtNum(m.units)} vehicles{m.models ? ` · ${m.models}` : ""}
      </p>
      <p className="small" style={{ margin: "8px 0 2px" }}>
        Same supplier, same kind of part, earlier at {m.earlierCarmakers} other carmaker{m.earlierCarmakers > 1 ? "s" : ""}:
      </p>
      <ul className="earlier">
        {m.earlier.map((h) => (
          <li key={h.campno}>
            {h.carmaker} <a href={h.nhtsaUrl} target="_blank" rel="noopener noreferrer">{h.id}</a>{" "}
            <span className="muted">({fmtDate(h.date)}) · {h.part}</span>
          </li>
        ))}
        {m.moreEarlier > 0 && <li className="muted">and {m.moreEarlier} more</li>}
      </ul>
      <p className="cite-line">
        Supplier as written: &ldquo;{m.supplierAsWritten}&rdquo; ·{" "}
        <a href={m.reportUrl} target="_blank" rel="noopener noreferrer">{m.reportFile}</a>
      </p>
    </li>
  );
}
