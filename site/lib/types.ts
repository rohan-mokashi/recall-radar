export type Recall = {
  id: string; // 23V-334
  campno: string;
  date: string; // ISO
  carmaker: string;
  filer: string;
  makes: string[];
  models: string[];
  units: number;
  component: string;
  supplier: string;
  supplierAsWritten: string;
  tier: string;
  source: string;
  investigations: string[];
  reportFile: string;
  reportUrl: string;
  nhtsaUrl: string;
};

export type Exposure = {
  carmaker: string;
  firstRecall: string;
  firstDate: string;
  recalls: number;
  units: number;
  earlierSignal: string | null;
  earlierSignalBy: string | null;
  leadDays: number | null;
};

export type Supplier = {
  name: string;
  recalls: number;
  units: number;
  carmakers: number;
  firstDate: string;
  firstRecall: string;
  lastDate: string;
  exposure: Exposure[];
};

export type Quote = { campno: string; recall: string; file: string; text: string; reportUrl: string };

export type Case = {
  id: string;
  supplier: string;
  title: string;
  summary: string;
  caveat: string;
  quotes: Quote[];
};

export type Data = {
  generated: string;
  scope: string;
  counts: { recalls: number; suppliersIdentified: number; reportsRead: number; bySource: Record<string, number> };
  cases: Case[];
  suppliers: Supplier[];
  recalls: Recall[];
};

/** Live feed written by the daily agent (data/state/feed.json). */
export type FeedRecall = {
  id: string; campno: string; date: string; carmaker: string; part: string; units: number;
  reportFile: string; reportUrl: string; nhtsaUrl: string;
};

export type FeedMatch = FeedRecall & {
  supplier: string; supplierAsWritten: string; models: string; alerted: boolean;
  earlier: FeedRecall[]; moreEarlier: number; earlierCarmakers: number; sameAreaOtherPart: number;
};

export type Feed = {
  generated: string;
  minAlertUnits: number;
  counts: {
    recallsChecked: number; supplierNamed: number; waiting: number; sharedSuppliers: number;
    matchesLastYear: number; alertsLastYear: number;
  };
  matches: FeedMatch[];
  latest: (FeedRecall & { supplier: string; inHouse: boolean })[];
};

export const FEED_URL =
  "https://raw.githubusercontent.com/rohan-mokashi/recall-radar/main/data/state/feed.json";

/** Airbag and inflator makers. Other names in the supplier field are plants,
 *  repairers or consultants that a report happened to list. */
export const AIRBAG_MAKERS = new Set([
  "Takata", "Joyson Safety Systems", "ARC Automotive", "Autoliv", "ZF-TRW",
  "Key Safety Systems", "Daicel", "Toyoda Gosei",
]);

export const OWN_RECALL = "Supplier's own recall";

export function fmtDate(iso: string): string {
  const d = new Date(iso + "T00:00:00Z");
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

export function fmtNum(n: number): string {
  return n.toLocaleString("en-GB");
}

export function fmtLead(days: number): string {
  if (days < 60) return `${days} days`;
  const months = Math.round(days / 30.44);
  if (months < 24) return `${months} months`;
  return `${(days / 365.25).toFixed(1)} years`;
}
