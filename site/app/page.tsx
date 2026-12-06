import raw from "@/data/recall-radar.json";
import Explorer from "@/components/Explorer";
import Timeline from "@/components/Timeline";
import LiveFeed from "@/components/LiveFeed";
import feedSnapshot from "@/data/feed.json";
import { AIRBAG_MAKERS, OWN_RECALL, type Data, type Feed, fmtDate, fmtNum } from "@/lib/types";

const data = raw as unknown as Data;

export default function Page() {
  const carmakers = new Set(data.recalls.filter((r) => r.carmaker !== OWN_RECALL).map((r) => r.carmaker));
  const makers = data.suppliers.filter((s) => AIRBAG_MAKERS.has(s.name));
  const units = data.recalls.filter((r) => r.carmaker !== OWN_RECALL).reduce((a, r) => a + r.units, 0);

  return (
    <main className="wrap">
      <header className="hero">
        <p className="eyebrow">Recall Radar</p>
        <h1>When one carmaker recalls a part, who else is exposed?</h1>
        <p className="lede">
          Car parts come from a small number of suppliers who sell to many carmakers. When a recall names a
          supplier, other carmakers using that supplier may be next. <strong>The supplier's name is not in
          NHTSA's recall database: it sits inside each recall's PDF report.</strong> Recall Radar reads those
          reports and joins the dots. It checks every new US vehicle recall each day, and below is a deep dive on airbag inflators.
        </p>
        <div className="stats">
          <div className="stat"><div className="value">{fmtNum(data.counts.recalls)}</div><div className="label">airbag-inflator rupture recalls, 2013–2026</div></div>
          <div className="stat"><div className="value">{fmtNum(data.counts.reportsRead)}</div><div className="label">NHTSA recall reports read</div></div>
          <div className="stat"><div className="value">{makers.length}</div><div className="label">airbag suppliers identified, across {carmakers.size} carmakers</div></div>
          <div className="stat"><div className="value">{(units / 1e6).toFixed(0)}M</div><div className="label">vehicles covered by carmaker recalls</div></div>
        </div>
      </header>

      <section aria-labelledby="live">
        <LiveFeed snapshot={feedSnapshot as unknown as Feed} />
      </section>

      <section aria-labelledby="cases">
        <h2 id="cases" style={{ marginBottom: 14 }}>Deep dive: airbag inflators</h2>
        {data.cases.map((c) => (
          <article className="card" key={c.id}>
            <h3 style={{ fontSize: 20 }}>{c.title}</h3>
            <p className="muted" style={{ margin: "4px 0 0" }}>{c.summary}</p>
            <Timeline supplier={c.supplier} recalls={data.recalls.filter((r) => r.supplier === c.supplier)} />
            <ul className="quotes">
              {c.quotes.map((q, i) => (
                <li key={i}>
                  <q>{q.text}</q>
                  <span className="cite">
                    Recall {q.recall} ·{" "}
                    <a href={q.reportUrl} target="_blank" rel="noopener noreferrer">{q.file}</a>
                  </span>
                </li>
              ))}
            </ul>
            <p className="caveat"><strong>Read with care:</strong> {c.caveat}</p>
          </article>
        ))}
      </section>

      <section aria-label="Explore the data">
        <Explorer data={data} />
      </section>

      <section className="card method" aria-labelledby="method">
        <h2 id="method">How it works</h2>
        <ol>
          <li>Select recalls from NHTSA's bulk recall file whose component is an airbag inflator and whose description mentions a rupture or explosion.</li>
          <li>Fetch each recall's Part 573 Safety Recall Report, the PDF the carmaker files with NHTSA, and read the supplier from its "Component Manufacturer" section. NHTSA has used three layouts for this section; each is handled.</li>
          <li>Where the report has no supplier field, use the supplier's own filing, a linked NHTSA investigation, or a manual reading whose quote is checked word for word against the report.</li>
          <li>Clean up names (Takata appears as "TK Holdings", "T.K. Holdings", "TK Global" and more), then compare dates: when a carmaker first recalled a supplier's parts, had another carmaker already filed a public recall naming the same supplier?</li>
        </ol>
        <h3 style={{ marginTop: 18 }}>Limits</h3>
        <ul className="muted small" style={{ paddingLeft: 20, margin: "6px 0 0" }}>
          <li>US recalls only. A supplier's other customers appear here only once they file a recall or join an investigation; this is not a full supply map.</li>
          <li>A shared supplier is a reason to check, not proof of the same defect. Root causes can differ between production lots and plants.</li>
          <li>Reports sometimes name the airbag module maker (tier 1) and sometimes the inflator maker (tier 2).</li>
          <li>Takata's recalls from 2015 onwards were coordinated by NHTSA, so its early-warning times say little about this method.</li>
        </ul>
      </section>

      <footer>
        Data: US National Highway Traffic Safety Administration (NHTSA) recall data and Part 573 reports, retrieved {fmtDate(data.generated)}.
        Recall Radar is an independent portfolio project and is not affiliated with NHTSA or any carmaker or supplier.
        Supplier names are shown as filed; nothing here is a safety determination. To check whether your vehicle has an open recall, use{" "}
        <a href="https://www.nhtsa.gov/recalls" target="_blank" rel="noopener noreferrer">nhtsa.gov/recalls</a>.
      </footer>
    </main>
  );
}
