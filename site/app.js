// Where-to-Live Explorer front end.
// Plain JavaScript, no framework: loads the JSON files that analysis/export_site_data.py writes,
// works out taxes and rent for every metro in the browser, and draws the list, map, compare and detail views.
"use strict";

const DATA = "data/";
const SHOW_FIRST = 25;
const MAX_COMPARE = 3;
const DEFAULT_JOB = "151211"; // Computer Systems Analysts
// 2026 Social Security wage base (SSA, Oct 2025) for the one-earner-couple payroll calculation.
const SS_WAGE_BASE_2026 = 184500;

const $ = (sel) => document.querySelector(sel);
const el = (tag, attrs = {}, html = "") => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (html) node.innerHTML = html;
  return node;
};
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---------- formatting ----------
const money = (v) => (v == null || isNaN(v) ? "—" : (v < 0 ? "−$" : "$") + Math.abs(Math.round(v)).toLocaleString("en-US"));
const moneyK = (v) => {
  if (v == null || isNaN(v)) return "—";
  const a = Math.abs(v), s = v < 0 ? "−$" : "$";
  return a >= 1e6 ? s + (a / 1e6).toFixed(1) + "M" : a >= 1e4 ? s + Math.round(a / 1e3) + "K" : s + (a / 1e3).toFixed(1) + "K";
};
const num = (v) => (v == null || isNaN(v) ? "—" : Math.round(v).toLocaleString("en-US"));
const pct = (v, d = 1) => (v == null || isNaN(v) ? "—" : v.toFixed(d) + "%");
const pts = (v) => (v == null || isNaN(v) ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(1) + " pts");
const ratio = (v) => (v == null || isNaN(v) ? "—" : v.toFixed(1) + "×");
const shortName = (name) => {
  // "Dallas-Fort Worth-Arlington, TX" -> "Dallas-Fort Worth"; keeps the state for context
  const [city, st] = name.split(", ");
  const parts = city.split("-");
  return (parts.length > 2 ? parts.slice(0, 2).join("-") : city) + (st ? ", " + st.split("-")[0] : "");
};

// ---------- what each ranking measure means ----------
const MEASURES = {
  left: { label: "Left after taxes & rent", high: true, fmt: money, unit: "/yr" },
  take_home: { label: "Take-home pay", high: true, fmt: money, unit: "/yr" },
  salary: { label: "Pay before taxes", high: true, fmt: money, unit: "/yr" },
  rent_pct: { label: "Rent as % of take-home", high: false, fmt: (v) => pct(v, 0) },
  rent: { label: "Rent", high: false, fmt: money, unit: "/mo" },
  employment: { label: "Jobs in this field", high: true, fmt: num },
  unemployment_12mo_avg: { label: "Unemployment rate", high: false, fmt: (v) => pct(v) },
  unemployment_change_1yr: { label: "Unemployment change, 1 yr", high: false, fmt: pts },
  home_price_to_income: { label: "Home price ÷ income", high: false, fmt: ratio },
  taxes: { label: "Total taxes", high: false, fmt: money, unit: "/yr" },
  take_home_real: { label: "Take-home at U.S.-average prices", high: true, fmt: money, unit: "/yr" },
  rpp_all: { label: "Prices vs. U.S. average", high: false, fmt: (v) => rppText(v) },
};
// When several measures are picked, cities are ordered by their average place across them.
const AVG = { label: "Average place", high: false, fmt: (v) => (v == null ? "—" : v.toFixed(1)) };
const SHORT = {
  left: "money left", take_home: "take-home", salary: "pay", rent_pct: "rent share", rent: "rent",
  employment: "jobs", unemployment_12mo_avg: "unemployment", unemployment_change_1yr: "job trend",
  home_price_to_income: "home prices", taxes: "taxes", take_home_real: "take-home at U.S. prices", rpp_all: "prices",
};
function rppText(v) {
  if (v == null) return "—";
  const d = v - 100;
  return Math.abs(d) < 0.5 ? "U.S. average" : `${Math.abs(d).toFixed(0)}% ${d > 0 ? "above" : "below"}`;
}
// Must-have limits: real thresholds, each a drop-down. A city must pass all of them to be ranked.
const LIMITS = {
  jobs: { label: "Jobs in your field", get: (r) => r.employment, test: (v, t) => v != null && v >= t,
          opts: [[0, "Any number"], [100, "100+ (default)"], [500, "500+"], [1000, "1,000+"], [5000, "5,000+"]], def: 100 },
  unemp: { label: "Unemployment rate", get: (r) => r.unemployment_12mo_avg, test: (v, t) => v != null && v < t,
           opts: [[0, "Any"], [3.5, "Under 3.5%"], [4, "Under 4%"], [4.5, "Under 4.5%"], [5, "Under 5%"]], def: 0 },
  rentpct: { label: "Rent as % of take-home", get: (r) => r.rent_pct, test: (v, t) => v != null && v < t,
             opts: [[0, "Any"], [15, "Under 15%"], [20, "Under 20%"], [25, "Under 25%"], [30, "Under 30%"]], def: 0 },
  hpi: { label: "Home price ÷ income", get: (r) => r.home_price_to_income, test: (v, t) => v != null && v < t,
         opts: [[0, "Any"], [3, "Under 3×"], [4, "Under 4×"], [5, "Under 5×"]], def: 0 },
  rpp: { label: "Prices vs. U.S. average", get: (r) => r.rpp_all, test: (v, t) => v != null && v <= t,
         opts: [[0, "Any"], [95, "5%+ below average"], [100, "At or below average"], [105, "Up to 5% above"], [110, "Up to 10% above"]], def: 0 },
};
// Table columns that map onto a value in a row.
const COLUMN_VALUE = {
  rank: (r) => r.rank, name: (r) => r.name, salary: (r) => r.salary, taxes: (r) => r.taxes,
  take_home: (r) => r.take_home, rent_yearly: (r) => r.rent_yearly, left: (r) => r.left, rent_pct: (r) => r.rent_pct,
  employment: (r) => r.employment, unemployment_12mo_avg: (r) => r.unemployment_12mo_avg,
  unemployment_change_1yr: (r) => r.unemployment_change_1yr, home_price_to_income: (r) => r.home_price_to_income,
  rpp_all: (r) => r.rpp_all, take_home_real: (r) => r.take_home_real,
};
// Which table column shows each measure.
const MEASURE_COL = { rent: "rent_yearly" };
const COL_MEASURE = { rent_yearly: "rent" };

// ---------- state (mirrored in the URL so any view can be shared) ----------
const state = {
  job: DEFAULT_JOB, group: "", hh: "single", pay: "median", salary: null,
  ranks: ["left"], rentsrc: "auto", minpop: 1000000, q: "", citytax: true,
  limits: Object.fromEntries(Object.entries(LIMITS).map(([k, L]) => [k, L.def])),
  view: "list", cmp: [], showAll: false, city: null,
};
function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  if (p.has("job")) state.job = p.get("job");
  if (["single", "couple1", "couple2"].includes(p.get("hh"))) state.hh = p.get("hh");
  if (p.has("salary")) { const s = parseMoney(p.get("salary")); if (s) { state.salary = s; state.pay = "mine"; } }
  if (p.has("rank")) { const r = p.get("rank").split(",").filter((k) => MEASURES[k]).slice(0, 4); if (r.length) state.ranks = [...new Set(r)]; }
  if (["auto", "fmr1", "fmr2", "census"].includes(p.get("rent"))) state.rentsrc = p.get("rent");
  for (const k of Object.keys(LIMITS)) if (p.has("min_" + k)) state.limits[k] = +p.get("min_" + k) || 0;
  if (p.has("pop")) state.minpop = +p.get("pop") || 0;
  if (p.has("q")) state.q = p.get("q");
  if (p.get("citytax") === "0") state.citytax = false;
  if (["list", "map", "compare"].includes(p.get("view"))) state.view = p.get("view");
  if (p.has("cmp")) state.cmp = p.get("cmp").split(",").filter(Boolean).slice(0, MAX_COMPARE);
  state.city = p.get("city");
}
function writeHash() {
  const p = new URLSearchParams();
  if (state.job !== DEFAULT_JOB) p.set("job", state.job);
  if (state.hh !== "single") p.set("hh", state.hh);
  if (state.pay === "mine" && state.salary) p.set("salary", state.salary);
  if (state.ranks.join() !== "left") p.set("rank", state.ranks.join(","));
  if (state.rentsrc !== "auto") p.set("rent", state.rentsrc);
  for (const [k, L] of Object.entries(LIMITS)) if (state.limits[k] !== L.def) p.set("min_" + k, state.limits[k]);
  if (state.minpop !== 1000000) p.set("pop", state.minpop);
  if (state.q) p.set("q", state.q);
  if (!state.citytax) p.set("citytax", "0");
  if (state.view !== "list") p.set("view", state.view);
  if (state.cmp.length) p.set("cmp", state.cmp.join(","));
  if (state.city) p.set("city", state.city);
  const h = p.toString();
  history.replaceState(null, "", h ? "#" + h : location.pathname + location.search);
}
function parseMoney(text) {
  if (text == null) return null;
  let t = String(text).trim().toLowerCase().replace(/[$,\s]/g, "");
  let mult = 1;
  if (t.endsWith("k")) { mult = 1e3; t = t.slice(0, -1); }
  const v = parseFloat(t) * mult;
  return isFinite(v) && v > 0 ? Math.round(v) : null;
}

// ---------- data ----------
let META, METROS, BY_CODE, OCC, TAX, MAP;
const jobCache = new Map();
const detailCache = new Map();
async function getJSON(path) {
  const res = await fetch(DATA + path);
  if (!res.ok) throw new Error(path + " " + res.status);
  return res.json();
}
async function loadJob(code) {
  if (!jobCache.has(code)) jobCache.set(code, getJSON(`jobs/${code}.json`));
  return jobCache.get(code);
}

// ---------- taxes ----------
// Linear interpolation over the PolicyEngine salary grid; past the top of the grid, extend the last slope.
function interp(xs, ys, x) {
  if (x <= xs[0]) return ys[0] * (x / (xs[0] || 1));
  let lo = 0, hi = xs.length - 1;
  if (x >= xs[hi]) return ys[hi] + (ys[hi] - ys[hi - 1]) / (xs[hi] - xs[hi - 1]) * (x - xs[hi]);
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; (xs[mid] <= x ? (lo = mid) : (hi = mid)); }
  const t = (x - xs[lo]) / (xs[hi] - xs[lo]);
  return ys[lo] + t * (ys[hi] - ys[lo]);
}
function taxesFor(metro, gross) {
  if (!metro.tax_state || gross == null || !TAX.jurisdictions[metro.tax_state]) return null; // Puerto Rico: no tax figures
  const filing = state.hh === "single" ? "single" : "joint";
  const loc = TAX.localities[metro.cbsa_code];
  let jur = metro.tax_state, flatRate = 0;
  if (state.citytax && loc) { if (loc.jurisdiction) jur = loc.jurisdiction; else flatRate = loc.rate || 0; }
  const grid = (TAX.jurisdictions[jur] || TAX.jurisdictions[metro.tax_state])[filing];
  const at = (k) => interp(TAX.salary, grid[k], gross);
  const t = { federal: at("federal"), state: at("state"), local: state.citytax ? at("local") + flatRate * gross : 0, payroll: at("payroll") };
  if (state.hh === "couple1") {
    // The joint grid splits pay evenly between two earners. With one earner, Social Security
    // stops at one wage base instead of two, so payroll tax is worked out for one person.
    t.payroll = 0.062 * Math.min(gross, SS_WAGE_BASE_2026) + 0.0145 * gross + 0.009 * Math.max(0, gross - 250000);
  }
  t.total = t.federal + t.state + t.local + t.payroll;
  return t;
}

// ---------- the numbers for every metro ----------
// "auto" = 1 bedroom for one person, 2 bedrooms for a couple.
function rentKind() {
  return state.rentsrc === "auto" ? (state.hh === "single" ? "fmr1" : "fmr2") : state.rentsrc;
}
function rentMonthly(m) {
  const k = rentKind();
  return k === "fmr2" ? m.fmr_2br : k === "census" ? m.median_gross_rent : m.fmr_1br;
}
function cityVsMetro(city, metro) {
  const d = Math.round(((city - metro) / metro) * 100);
  return d === 0 ? "about the same as" : `${Math.abs(d)}% ${d > 0 ? "above" : "below"}`;
}
function rentLabel() {
  const k = rentKind();
  return k === "fmr2" ? "2-bedroom Fair Market Rent" : k === "census" ? "Census median rent" : "1-bedroom Fair Market Rent";
}
let JOB = null; // current job file
function computeRows() {
  const F = JOB.fields, iMed = F.indexOf("median_annual_wage"), iEmp = F.indexOf("employment"),
    iTop = F.indexOf("median_top_coded"), i25 = F.indexOf("wage_pct25"), i75 = F.indexOf("wage_pct75"),
    iLQ = F.indexOf("location_quotient");
  return METROS.map((m) => {
    const w = JOB.metros[m.cbsa_code];
    const median = w ? w[iMed] : null;
    let salary = null;
    if (state.pay === "mine") salary = state.salary;
    else if (median != null) salary = state.hh === "couple2" ? median * 2 : median;
    const tax = taxesFor(m, salary);
    const rent = rentMonthly(m);
    const take_home = tax ? salary - tax.total : null;
    const rent_yearly = rent != null ? rent * 12 : null;
    const left = take_home != null && rent_yearly != null ? take_home - rent_yearly : null;
    return {
      ...m, metro: m, median, topCoded: w ? !!w[iTop] : false, p25: w ? w[i25] : null, p75: w ? w[i75] : null,
      lq: w ? w[iLQ] : null, employment: w ? w[iEmp] : null, salary, tax, taxes: tax ? tax.total : null,
      take_home, rent, rent_yearly, left,
      // BEA's price index covers rent too, so it adjusts take-home pay (not money left after rent).
      take_home_real: take_home != null && m.rpp_all ? (take_home * 100) / m.rpp_all : null, rent_pct: take_home > 0 && rent_yearly != null ? (rent_yearly / take_home) * 100 : null,
    };
  });
}
function measureOf(r, key) { return key === "rent" ? r.rent : key === "avg_place" ? r.avg_place : r[key]; }
function isMulti() { return state.ranks.length > 1; }
function primaryMeasure() { return isMulti() ? AVG : MEASURES[state.ranks[0]]; }
function passesLimits(r) {
  return Object.entries(LIMITS).every(([k, L]) => !state.limits[k] || L.test(L.get(r), state.limits[k]));
}
// Place of every city on each chosen measure (1 = best), then order by the one measure,
// or by the average of the places when several are chosen. Ties go to the bigger metro.
function rankRows(rows) {
  for (const key of state.ranks) {
    const high = MEASURES[key].high;
    const has = rows.filter((r) => measureOf(r, key) != null)
      .sort((a, b) => (high ? measureOf(b, key) - measureOf(a, key) : measureOf(a, key) - measureOf(b, key)) || b.population - a.population);
    rows.forEach((r) => ((r.places ||= {})[key] = null));
    has.forEach((r, i) => (r.places[key] = i + 1));
  }
  rows.forEach((r) => {
    const p = state.ranks.map((k) => r.places[k]);
    r.avg_place = p.every((x) => x != null) ? p.reduce((a, b) => a + b, 0) / p.length : null;
  });
  const sortKey = isMulti() ? "avg_place" : state.ranks[0];
  const high = isMulti() ? false : MEASURES[sortKey].high;
  const has = rows.filter((r) => measureOf(r, sortKey) != null), missing = rows.filter((r) => measureOf(r, sortKey) == null);
  has.sort((a, b) => (high ? measureOf(b, sortKey) - measureOf(a, sortKey) : measureOf(a, sortKey) - measureOf(b, sortKey))
    || (a.places[state.ranks[0]] ?? 1e9) - (b.places[state.ranks[0]] ?? 1e9) || b.population - a.population);
  has.forEach((r, i) => (r.rank = i + 1));
  missing.forEach((r) => (r.rank = null));
  return has.concat(missing);
}
// Rank among metros of the chosen size that pass every must-have.
// The search box then only hides rows, so ranks don't change as you type.
let PASSING = 0, SIZED = 0;
function visibleRows(all) {
  const q = state.q.trim().toLowerCase();
  all.forEach((r) => { r.rank = null; r.places = {}; r.avg_place = null; });
  const sized = all.filter((r) => r.population >= state.minpop);
  const passing = sized.filter(passesLimits);
  SIZED = sized.length; PASSING = passing.length;
  return rankRows(passing).filter((r) => !q || r.name.toLowerCase().includes(q));
}
let ROWS = [], VISIBLE = [];

// ---------- controls ----------
function fillGroups() {
  const sel = $("#group");
  sel.innerHTML = "";
  sel.append(el("option", { value: "" }, "All fields"));
  OCC.groups.forEach((g) => sel.append(el("option", { value: g }, esc(g))));
  sel.value = state.group;
}
function fillJobs() {
  const sel = $("#job");
  const jobs = OCC.jobs.filter((j) => !state.group || j.group === state.group || j.code === "000000");
  jobs.sort((a, b) => (a.code === "000000" ? -1 : b.code === "000000" ? 1 : a.name.localeCompare(b.name)));
  sel.innerHTML = "";
  jobs.forEach((j) => sel.append(el("option", { value: j.code }, esc(j.name))));
  if (!jobs.some((j) => j.code === state.job)) state.job = jobs[jobs.length > 1 ? 1 : 0].code;
  sel.value = state.job;
  const j = OCC.jobs.find((x) => x.code === state.job);
  $("#job-meta").textContent = j ? `${num(j.us_employment)} people do this job in the U.S. · pay published in ${j.metros_with_pay} metros` : "";
}
function fillLimits() {
  $("#limits").innerHTML = Object.entries(LIMITS).map(([k, L]) => `<label class="limit"><span>${esc(L.label)}</span>
    <select id="lim-${k}" data-lim="${k}">${L.opts.map(([v, t]) => `<option value="${v}">${esc(t)}</option>`).join("")}</select></label>`).join("");
}
function renderAlso() {
  const primary = state.ranks[0];
  $("#also").innerHTML = Object.keys(MEASURES).filter((k) => k !== primary).map((k) => {
    const on = state.ranks.includes(k);
    return `<button type="button" class="chip${on ? " on" : ""}" data-also="${k}" aria-pressed="${on}">${on ? "✓ " : ""}${esc(SHORT[k])}</button>`;
  }).join("");
}
function setSeg(id, value) {
  document.querySelectorAll(`#${id} button`).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === value)));
}
function syncControls() {
  setSeg("household", state.hh);
  setSeg("paymode", state.pay);
  $("#salary-wrap").classList.toggle("hidden", state.pay !== "mine");
  $("#salary-hint").classList.toggle("hidden", false);
  if (state.salary && document.activeElement !== $("#salary")) $("#salary").value = state.salary.toLocaleString("en-US");
  $("#salary").setAttribute("aria-label", state.hh === "single" ? "Your yearly pay before taxes" : "Your household's yearly pay before taxes");
  $("#salary").placeholder = state.hh === "couple2" ? "e.g. 150,000 combined" : "e.g. 85,000";
  $("#salary-hint").textContent = salaryHint();
  $("#rankby").value = state.ranks[0];
  renderAlso();
  Object.keys(LIMITS).forEach((k) => ($("#lim-" + k).value = String(state.limits[k])));
  const nLim = Object.entries(LIMITS).filter(([k, L]) => state.limits[k] && !(k === "jobs" && L.def === state.limits[k])).length;
  $("#limits-hint").textContent = `${PASSING} of ${SIZED} metro areas pass.` + (state.limits.jobs ? " Jobs counts come from BLS for the job you picked." : "");
  $("#mbar-note").textContent = state.ranks.map((k) => SHORT[k]).join(" + ") + ` · ${PASSING} cities`;
  $("#filters-done").textContent = PASSING ? `Show ${PASSING} cities` : "No cities pass. Loosen a must-have";
  $("#rank-note").textContent = " · " + state.ranks.map((k) => SHORT[k]).join(" + ") + (nLim ? ` · ${nLim} must-have${nLim > 1 ? "s" : ""}` : "");
  $("#rentsrc").value = state.rentsrc;
  $("#minpop").value = String(state.minpop);
  if (document.activeElement !== $("#search")) $("#search").value = state.q;
  $("#citytax").checked = state.citytax;
}
function salaryHint() {
  const who = { single: "you", couple1: "one earner, filing jointly", couple2: "two earners, filing jointly" }[state.hh];
  if (state.pay === "mine") {
    if (!state.salary) return state.hh === "single" ? "Type your yearly pay before taxes." : "Type your household's combined yearly pay before taxes.";
    return `Using ${money(state.salary)} a year in every city (${who}). Taxes still change by city.`;
  }
  if (state.hh === "couple2") return "Each partner earns the local median for this job, so household pay is twice the median.";
  if (state.hh === "couple1") return "One partner earns the local median for this job; you file jointly.";
  return "Using what a typical worker in this job earns in each city.";
}

// ---------- list view ----------
function cmpButton(code) {
  const on = state.cmp.includes(code);
  return `<button class="cmp-btn${on ? " on" : ""}" data-cmp="${code}" aria-pressed="${on}" aria-label="${on ? "Remove from" : "Add to"} compare" title="${on ? "Remove from" : "Add to"} compare">${on ? "★" : "☆"}</button>`;
}
function payCell(r) { return r.topCoded && state.pay === "median" ? "≥" + money(r.salary) : money(r.salary); }
function placesText(r) {
  return state.ranks.map((k) => `#${r.places[k] ?? "—"} ${SHORT[k]}`).join(" · ");
}
// Columns tucked away until "Show 5 more columns" (they stay visible while you rank by them).
const OPT_COLS = new Set(["take_home", "rent_pct", "employment", "unemployment_change_1yr", "home_price_to_income"]);
// Where a year's pay goes, as one bar: taxes, rent, then what's left (nothing drawn if there's no tax data).
function payBar(r) {
  if (!r.salary || !r.tax || r.rent_yearly == null) return "";
  const parts = [["t", r.taxes], ["r", r.rent_yearly], ["l", Math.max(r.left, 0)]];
  const total = Math.max(r.salary, r.taxes + r.rent_yearly);
  return `<div class="paybar" role="img" aria-label="Of ${money(r.salary)}: taxes ${money(r.taxes)}, rent ${money(r.rent_yearly)}, left ${money(r.left)}">${
    parts.map(([c, v]) => (v > 0 ? `<span class="${c}" style="width:${(v / total) * 100}%"></span>` : "")).join("")}</div>`;
}
function renderList() {
  const jobName = jobLabel();
  const M = primaryMeasure();
  $("#rank-title").textContent = isMulti() ? `Ranked by average place: ${state.ranks.map((k) => SHORT[k]).join(", ")}` : `Ranked by ${M.label.toLowerCase()}`;
  const popText = state.minpop ? $("#minpop").selectedOptions[0].textContent : "all sizes";
  $("#rank-summary").textContent = `${PASSING} of ${SIZED} metro areas (${popText}) · ${jobName}`;

  const rows = VISIBLE;
  const shown = state.showAll ? rows : rows.slice(0, SHOW_FIRST);
  const keyCols = state.ranks.map((k) => MEASURE_COL[k] || k);
  document.querySelectorAll("thead th[data-k]").forEach((th) => {
    const sorted = !isMulti() && keyCols[0] === th.dataset.k;
    th.classList.toggle("sorted", keyCols.includes(th.dataset.k));
    th.setAttribute("aria-sort", sorted ? (MEASURES[state.ranks[0]].high ? "descending" : "ascending") : "none");
  });
  const empty = `No metro areas pass. Loosen a must-have, pick a bigger area or clear the search.`;
  $("#rows").innerHTML = shown.map((r) => {
    const td = (k, v, extra = "") => `<td class="${keyCols.includes(k) ? "key " : ""}${OPT_COLS.has(k) ? "opt-col " : ""}${extra}">${v}</td>`;
    return `<tr data-cbsa="${r.cbsa_code}">
      ${td("rank", r.rank ?? "—")}<td>${esc(shortName(r.name))}${isMulti() ? `<span class="places">avg place ${AVG.fmt(r.avg_place)} · ${placesText(r)}</span>` : ""}</td>
      ${td("salary", payCell(r))}${td("taxes", money(r.taxes))}${td("take_home", money(r.take_home))}
      ${td("rent_yearly", money(r.rent_yearly))}${td("left", money(r.left))}${td("rent_pct", pct(r.rent_pct, 0))}
      ${td("employment", num(r.employment))}${td("unemployment_12mo_avg", pct(r.unemployment_12mo_avg))}
      ${td("unemployment_change_1yr", pts(r.unemployment_change_1yr), r.unemployment_change_1yr > 0 ? "up" : r.unemployment_change_1yr < 0 ? "down" : "")}
      ${td("home_price_to_income", ratio(r.home_price_to_income))}${td("rpp_all", rppText(r.rpp_all))}<td>${cmpButton(r.cbsa_code)}</td></tr>`;
  }).join("") || `<tr><td colspan="14" class="empty">${empty}</td></tr>`;

  $("#cards").innerHTML = shown.map((r) => {
    const k0 = state.ranks[0], M0 = MEASURES[k0];
    // Money left is shown per month on cards: it's how most people budget.
    const big = isMulti()
      ? `${AVG.fmt(r.avg_place)} <small>average place</small>`
      : k0 === "left"
        ? `${money(r.left != null ? r.left / 12 : null)}<small>/mo</small> <small>left after taxes &amp; rent</small>`
        : `${M0.fmt(measureOf(r, k0))}${M0.unit ? `<small>${M0.unit}</small>` : ""} <small>${esc(M0.label.toLowerCase())}</small>`;
    return `<article class="mcard" data-cbsa="${r.cbsa_code}" tabindex="0">
      <div class="mcard-top"><span class="rank">${r.rank ? "#" + r.rank : "—"}</span>
        <span class="name">${esc(r.name)}</span>${cmpButton(r.cbsa_code)}</div>
      <div class="big">${big}</div>
      ${payBar(r)}
      ${isMulti() ? `<p class="places card-places">${placesText(r)}</p>` : ""}
      <dl>
        <dt>Pay</dt><dd>${payCell(r)}/yr</dd>
        <dt>Taxes</dt><dd>${money(r.taxes)}/yr</dd>
        <dt>Rent</dt><dd>${money(r.rent)}/mo</dd>
      </dl>
    </article>`;
  }).join("") || `<p class="empty">${empty}</p>`;
  if (shown.length && shown.some((r) => r.salary && r.tax)) {
    $("#cards").insertAdjacentHTML("afterbegin", `<div class="paybar-legend" aria-hidden="true"><span><i style="background:var(--c1)"></i>Taxes</span><span><i style="background:var(--c5)"></i>Rent</span><span><i style="background:var(--c6)"></i>Left over</span></div>`);
  }

  $("#more").classList.toggle("hidden", rows.length <= SHOW_FIRST);
  $("#more").textContent = state.showAll ? "Show top 25 only" : `Show all ${rows.length}`;
}
function jobLabel() {
  const j = OCC.jobs.find((x) => x.code === state.job);
  if (state.pay === "mine") return state.salary ? `${money(state.salary)} salary` : "enter your salary";
  return j ? j.name : "";
}

// ---------- map view ----------
const SVGNS = "http://www.w3.org/2000/svg";
// The map outline (map.json) is only needed for the Map view, so it loads the first time
// someone opens the map instead of with the rest of the data.
let mapLoading = null;
function renderMap() {
  if (!MAP) {
    $("#map").innerHTML = `<p class="hint">Loading map…</p>`;
    mapLoading ||= getJSON("map.json").then((m) => { MAP = m; if (state.view === "map") renderMap(); })
      .catch(() => { mapLoading = null; $("#map").innerHTML = `<p class="empty">Couldn't load the map. Try again.</p>`; });
    return;
  }
  const M = primaryMeasure(), key = isMulti() ? "avg_place" : state.ranks[0];
  $("#map-title").textContent = `Map: ${M.label.toLowerCase()}`;
  const rows = VISIBLE.filter((r) => MAP.points[r.cbsa_code]);
  const vals = rows.map((r) => measureOf(r, key)).filter((v) => v != null).sort((a, b) => a - b);
  // Quintile cut points from the real values of the metros shown.
  const q = [0.2, 0.4, 0.6, 0.8].map((p) => vals[Math.min(vals.length - 1, Math.floor(p * vals.length))]);
  const bucket = (v) => { let b = 0; while (b < 4 && v >= q[b]) b++; return M.high ? b : 4 - b; }; // 4 = best
  $("#map-summary").textContent = `${rows.length} metro areas · ${jobLabel()}`;

  // Legend lists real value ranges, best first.
  const ranges = [];
  const edges = [vals[0], ...q, vals[vals.length - 1]];
  for (let i = 0; i < 5; i++) ranges.push([edges[i], edges[i + 1]]);
  const order = M.high ? [4, 3, 2, 1, 0] : [0, 1, 2, 3, 4];
  $("#map-legend").innerHTML = vals.length ? order.map((i, n) => {
    const shade = M.high ? i + 1 : 5 - i;
    return `<span><i style="background:var(--s${shade})"></i>${n === 0 ? "Best fifth: " : ""}${M.fmt(ranges[i][0])} to ${M.fmt(ranges[i][1])}</span>`;
  }).join("") + `<span><i style="background:var(--muted-mark)"></i>No data</span>` : "";

  const svg = document.createElementNS(SVGNS, "svg");
  svg.setAttribute("viewBox", `0 0 ${MAP.width} ${MAP.height}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Map of U.S. metro areas shaded by ${M.label.toLowerCase()}`);
  svg.innerHTML = `<path class="nation" d="${MAP.nation}"/><path class="borders" d="${MAP.borders}"/>`;
  const sorted = rows.slice().sort((a, b) => b.population - a.population); // small circles drawn on top
  const wide = window.innerWidth >= 760;
  for (const r of sorted) {
    const [x, y] = MAP.points[r.cbsa_code];
    const v = measureOf(r, key);
    const c = document.createElementNS(SVGNS, "circle");
    c.setAttribute("cx", x); c.setAttribute("cy", y);
    c.setAttribute("r", ((wide ? 2.5 : 4) + Math.sqrt(r.population) / (wide ? 230 : 190)).toFixed(1));
    c.setAttribute("fill", v == null ? "var(--muted-mark)" : `var(--s${bucket(v) + 1})`);
    c.dataset.cbsa = r.cbsa_code;
    c.setAttribute("tabindex", "0");
    c.setAttribute("aria-label", `${r.name}: ${M.fmt(v)}`);
    svg.append(c);
  }
  // Name the three best metros on the map.
  const best = VISIBLE.filter((r) => r.rank && MAP.points[r.cbsa_code]).sort((a, b) => a.rank - b.rank).slice(0, 3);
  for (const r of best) {
    const [x, y] = MAP.points[r.cbsa_code];
    const t = document.createElementNS(SVGNS, "text");
    t.setAttribute("x", x); t.setAttribute("y", y - 10 - Math.sqrt(r.population) / 230);
    t.setAttribute("text-anchor", x > MAP.width - 120 ? "end" : x < 120 ? "start" : "middle");
    t.setAttribute("class", "map-label");
    t.setAttribute("font-size", (13 * MAP.width / Math.max(300, $("#map").clientWidth || MAP.width)).toFixed(1));
    t.textContent = `#${r.rank} ${shortName(r.name).split(",")[0]}`;
    svg.append(t);
  }
  const box = $("#map");
  box.innerHTML = "";
  box.append(svg);
}

// ---------- compare view ----------
// The key rows show first; the rest open with "Show all".
let cmpAll = false;
const CMP_KEY_ROWS = 7;
function renderCompare() {
  const badge = $("#cmp-count");
  badge.textContent = state.cmp.length;
  badge.classList.toggle("hidden", !state.cmp.length);
  renderOffer();
  const box = $("#compare");
  const picked = state.cmp.map((c) => ROWS.find((r) => r.cbsa_code === c)).filter(Boolean);
  const options = ROWS.slice().sort((a, b) => a.name.localeCompare(b.name))
    .filter((r) => !state.cmp.includes(r.cbsa_code))
    .map((r) => `<option value="${r.cbsa_code}">${esc(r.name)}</option>`).join("");
  // Picker bar at the top: one chip per chosen city (tap ✕ to remove) and a drop-down to add one.
  const chips = picked.map((r) => `<span class="cmp-chip"><button class="link" data-open="${r.cbsa_code}">${esc(shortName(r.name))}</button>
      <button class="x" data-uncmp="${r.cbsa_code}" aria-label="Remove ${esc(r.name)}">✕</button></span>`).join("");
  const adder = state.cmp.length < MAX_COMPARE ? `<label class="cmp-add"><span class="sr">Add a city</span>
      <select id="cmp-add"><option value="">+ Add a city (${state.cmp.length} of ${MAX_COMPARE})</option>${options}</select></label>` : "";
  const top3 = VISIBLE.slice(0, MAX_COMPARE).filter((r) => !state.cmp.includes(r.cbsa_code));
  const quick = picked.length < MAX_COMPARE && top3.length
    ? `<button class="btn" id="cmp-top">Add the top ${Math.min(top3.length, MAX_COMPARE - picked.length)} from your list</button>` : "";
  const picker = `<div class="cmp-picks">${chips}${adder}</div>`;
  if (!picked.length) {
    box.innerHTML = `${picker}<div class="empty">
      <svg viewBox="0 0 64 64" aria-hidden="true"><rect x="6" y="30" width="12" height="28" rx="3" fill="var(--s2)"/><rect x="26" y="14" width="12" height="44" rx="3" fill="var(--s4)"/><rect x="46" y="24" width="12" height="34" rx="3" fill="var(--s3)"/></svg>
      <p>See up to 3 cities side by side. Pick them above, tap ☆ on any city in the list, or start with your top 3.</p>${quick}</div>`;
    return;
  }
  // The first CMP_KEY_ROWS rows answer "where would I be better off"; the rest are detail.
  const rowsDef = [
    ["Left after taxes & rent, per month", (r) => (r.left != null ? r.left / 12 : null), true, money],
    ["Pay before taxes", (r) => r.salary, true, payCell],
    ["Take-home pay", (r) => r.take_home, true, money],
    [`Rent per month (${rentLabel().toLowerCase()})`, (r) => r.rent, false, money],
    ["Prices vs. U.S. average", (r) => r.rpp_all, false, rppText],
    ["Jobs in this field", (r) => r.employment, true, num],
    ["Unemployment rate (12-mo avg)", (r) => r.unemployment_12mo_avg, false, (v) => pct(v)],
    ["Left after taxes & rent, per year", (r) => r.left, true, money],
    ["Federal income tax", (r) => r.tax?.federal, false, money],
    ["State income tax", (r) => r.tax?.state, false, money],
    ["City / county income tax", (r) => r.tax?.local, false, money],
    ["Social Security & Medicare", (r) => r.tax?.payroll, false, money],
    ["Take-home at U.S.-average prices", (r) => r.take_home_real, true, money],
    ["Rent as % of take-home", (r) => r.rent_pct, false, (v) => pct(v, 0)],
    ["Unemployment change, 1 yr", (r) => r.unemployment_change_1yr, false, pts],
    ["Median home value", (r) => r.median_home_value, false, money],
    ["Home price ÷ household income", (r) => r.home_price_to_income, false, ratio],
    ["People", (r) => r.population, null, (v) => (v >= 1e6 ? (v / 1e6).toFixed(1) + "M" : Math.round(v / 1e3) + "K")],
  ];
  const shownRows = cmpAll ? rowsDef : rowsDef.slice(0, CMP_KEY_ROWS);
  const head = picked.map((r) => `<th scope="col"><span class="cmp-name">${esc(shortName(r.name))}</span></th>`).join("");
  const body = shownRows.map(([label, get, high, fmt], n) => {
    const vals = picked.map(get);
    const valid = vals.filter((v) => v != null);
    const best = high == null || valid.length < 2 ? null : high ? Math.max(...valid) : Math.min(...valid);
    return `<tr${n === 0 ? ' class="lead"' : ""}><td>${label}</td>${picked.map((r, i) => {
      const v = vals[i];
      const shown = fmt === payCell ? payCell(r) : fmt(v);
      return `<td class="${v != null && v === best ? "best" : ""}">${shown}${v != null && v === best ? ' <span class="sr">(best)</span>' : ""}</td>`;
    }).join("")}</tr>`;
  }).join("");
  const more = `<button class="btn more" id="cmp-more" type="button">${cmpAll ? "Show fewer rows" : `Show all ${rowsDef.length} rows (taxes, housing, job market)`}</button>`;
  box.innerHTML = `${picker}${picked.length < 2 && quick ? `<p class="hint">Add another city to compare. ${quick}</p>` : ""}
    <p class="hint" style="margin-top:0">${esc(jobLabel())} · ${esc(hhLabel())} · <span class="best-key">green</span> = best of the cities shown. Tap a city name for its full page.</p>
    <div class="table-wrap always"><table class="cmp-table" style="--n:${picked.length}"><thead><tr><th></th>${head}</tr></thead><tbody>${body}</tbody></table></div>
    ${more}`;
}
// ---------- job offer check ----------
// Same household, rent and city-tax settings as the rest of the page.
const offer = { a: null, b: null, sal: null };
function leftAt(m, gross) {
  const t = taxesFor(m, gross), rent = rentMonthly(m);
  if (!t || rent == null) return null;
  return { take: gross - t.total, left: gross - t.total - rent * 12 };
}
// Find the pay in city m where f(pay) reaches target. f rises with pay, so halve the range until close.
function solvePay(m, f, target) {
  let lo = 0, hi = 5e6;
  if (f(hi) == null || f(hi) < target) return null;
  for (let i = 0; i < 60 && hi - lo > 1; i++) { const mid = (lo + hi) / 2; f(mid) < target ? (lo = mid) : (hi = mid); }
  return hi;
}
function fillOffer() {
  const opts = METROS.slice().sort((a, b) => a.name.localeCompare(b.name))
    .filter((m) => m.tax_state && TAX.jurisdictions[m.tax_state])
    .map((m) => `<option value="${m.cbsa_code}">${esc(m.name)}</option>`).join("");
  $("#offer-a").innerHTML = opts; $("#offer-b").innerHTML = opts;
}
function renderOffer() {
  const top = VISIBLE.filter((r) => r.rank);
  offer.a ||= state.cmp[0] || "35620";
  offer.b ||= state.cmp[1] || top[0]?.cbsa_code || "19100";
  $("#offer-a").value = offer.a; $("#offer-b").value = offer.b;
  const A = BY_CODE[offer.a], B = BY_CODE[offer.b];
  let sal = offer.sal;
  if (!sal) {
    const r = ROWS.find((x) => x.cbsa_code === offer.a);
    sal = state.pay === "mine" && state.salary ? state.salary : r?.salary;
    $("#offer-sal").placeholder = sal ? sal.toLocaleString("en-US") : "e.g. 85,000";
  }
  const out = $("#offer-out");
  if (!A || !B || !sal) { out.innerHTML = `<p class="hint">Enter a salary to compare.</p>`; return; }
  const a = leftAt(A, sal);
  if (!a) { out.innerHTML = `<p class="hint">No tax or rent figures for one of these areas.</p>`; return; }
  const needLeft = solvePay(B, (g) => leftAt(B, g)?.left, a.left);
  const realA = A.rpp_all ? (a.take * 100) / A.rpp_all : null;
  const needReal = realA != null && B.rpp_all ? solvePay(B, (g) => (leftAt(B, g)?.take * 100) / B.rpp_all, realA) : null;
  const diff = (v) => { const d = (v / sal - 1) * 100; return `${d >= 0 ? "+" : "−"}${Math.abs(d).toFixed(0)}%`; };
  const nameA = esc(shortName(A.name)), nameB = esc(shortName(B.name));
  out.innerHTML = `
    <div class="offer-result">
      <div><span>To keep the same money after taxes &amp; rent</span><b>${money(needLeft)}</b><small>${needLeft ? diff(needLeft) + " vs. " + money(sal) : "—"}</small></div>
      <div><span>To keep the same buying power (all prices)</span><b>${money(needReal)}</b><small>${needReal ? diff(needReal) + " vs. " + money(sal) : "No BEA price data"}</small></div>
    </div>
    <p class="hint">${money(sal)} in ${nameA} leaves ${money(a.left)} a year (${money(a.left / 12)}/mo) after taxes and ${esc(rentLabel().toLowerCase())} (${esc(hhLabel())}).
      The first figure matches that in ${nameB}. The second matches take-home pay adjusted for overall local prices (BEA), which counts rent, goods and services together.</p>`;
}

function hhLabel() { return { single: "single", couple1: "couple, 1 income", couple2: "couple, 2 incomes" }[state.hh]; }
function toggleCompare(code) {
  const i = state.cmp.indexOf(code);
  if (i >= 0) state.cmp.splice(i, 1);
  else if (state.cmp.length < MAX_COMPARE) { state.cmp.push(code); track("compare_add"); }
  else { toast(`You can compare up to ${MAX_COMPARE} cities. Remove one first.`); return; }
  writeHash();
  renderList(); renderCompare();
  if (state.city === code) openDetail(code);
}

// ---------- detail sheet ----------
async function openDetail(code) {
  const r = ROWS.find((x) => x.cbsa_code === code);
  if (!r) return;
  if (state.city !== code || !$("#detail").open) track("city_open", { city: shortName(r.name), job: jobLabel() });
  state.city = code; writeHash();
  const dlg = $("#detail");
  $("#detail-title").innerHTML = `${esc(r.name)}<span class="sub">${num(r.population)} people · ${esc(jobLabel())} · ${esc(hhLabel())}</span>`;
  const t = r.tax;
  const loc = TAX.localities[code];
  const parts = t ? [
    ["Federal income tax", t.federal, "--c1"], ["State income tax", t.state, "--c2"],
    ["City / county income tax", t.local, "--c3"], ["Social Security & Medicare", t.payroll, "--c4"],
    [`Rent (${rentLabel().toLowerCase()})`, r.rent_yearly, "--c5"], ["Left over", r.left, "--c6"],
  ] : [];
  const total = r.salary || 1;
  const bar = parts.map(([n, v, c]) => (v > 0 ? `<span style="width:${(v / total) * 100}%;background:var(${c})" title="${esc(n)}: ${money(v)}"></span>` : "")).join("");
  const legend = parts.map(([n, v, c]) => `<div><i style="background:var(${c})"></i>${esc(n)}</div><div>${money(v)}/yr · ${money(v != null ? v / 12 : null)}/mo</div>`).join("");
  const notCounted = r.rpp_all
    ? `<p class="hint">"Left over" still has to cover food, transportation, health care and savings. Prices here overall are ${esc(Math.abs(r.rpp_all - 100) < 0.5 ? "about the U.S. average" : rppText(r.rpp_all) + " the U.S. average")} (BEA). <a href="#how" data-how>How these numbers work</a></p>`
    : `<p class="hint">"Left over" still has to cover food, transportation, health care and savings. <a href="#how" data-how>How these numbers work</a></p>`;
  const short = r.left != null && r.left < 0 ? `<p class="hint">Taxes and rent add up to more than this pay, so you'd be ${money(-r.left)} a year short.</p>` : "";
  const refund = t && t.federal < 0 ? `<p class="hint">Federal tax is negative because refundable credits (like the Earned Income Tax Credit) are larger than the tax at this pay.</p>` : "";

  let localNote = "";
  if (loc && state.citytax) {
    const how = loc.rate ? `${(loc.rate * 100).toFixed(2).replace(/0$/, "")}% of wages` : "calculated by PolicyEngine";
    localNote = `<p class="hint">City/county tax: ${esc(loc.name)}, ${how} (<a href="${esc(loc.source)}" target="_blank" rel="noopener">source</a>). Assumes you live in that city; suburbs often pay less or nothing.</p>`;
  } else if (loc && !state.citytax) localNote = `<p class="hint">${esc(loc.name)} has a local income tax, but it's switched off in your settings.</p>`;

  const payRange = r.p25 != null && r.p75 != null ? payRangeHTML(r) : `<p class="hint">BLS doesn't publish a pay range for this job here.</p>`;
  dlg.querySelector("#detail-body").innerHTML = `
    <div class="stats">
      <div class="stat"><b>${money(r.left != null ? r.left / 12 : null)}</b><span>left each month after taxes &amp; rent</span></div>
      <div class="stat"><b>${money(r.take_home)}</b><span>take-home pay a year</span></div>
      <div class="stat"><b>${pct(r.rent_pct, 0)}</b><span>of take-home goes to rent</span></div>
    </div>
    <h4>Where ${payCell(r)} a year goes</h4>
    ${t ? `<div class="stack" role="img" aria-label="Breakdown of pay into taxes, rent and money left">${bar}</div><div class="stack-legend">${legend}</div>${short}${refund}${localNote}${notCounted}`
        : `<p class="hint">No tax figures for Puerto Rico, or no pay published for this job here.</p>`}
    <h4>Pay range for ${esc(OCC.jobs.find((j) => j.code === state.job)?.name || "this job")}</h4>
    ${payRange}
    <h4>Housing</h4>
    <div class="stats">
      <div class="stat"><b>${money(r.fmr_1br)}</b><span>1-bedroom Fair Market Rent / mo (HUD ${esc(META.sources.hud_fmr)})</span></div>
      <div class="stat"><b>${money(r.fmr_2br)}</b><span>2-bedroom Fair Market Rent / mo</span></div>
      <div class="stat"><b>${money(r.median_gross_rent)}</b><span>Census median rent / mo, whole metro (${esc(META.sources.census_acs_5yr)})</span></div>
      ${r.main_city_rent ? `<div class="stat"><b>${money(r.main_city_rent)}</b><span>Census median rent / mo, ${esc(r.main_city_name)} city only</span></div>` : ""}
      <div class="stat"><b>${money(r.median_home_value)}</b><span>median home value · ${ratio(r.home_price_to_income)} household income</span></div>
    </div>
    <p class="hint">Fair Market Rent is HUD's figure for a modest apartment (about 40% of recently rented ones cost less), including utilities, across the whole metro, suburbs too. Census medians include long-time renters, so they trail what new renters pay.${r.main_city_rent && r.median_gross_rent ? ` ${esc(r.main_city_name)} itself has a median rent ${cityVsMetro(r.main_city_rent, r.median_gross_rent)} the metro's.` : ""}</p>
    <h4>Cost of living <small class="muted">(BEA ${esc(String(META.sources.bea_rpp))}, U.S. = 100)</small></h4>
    ${r.rpp_all ? `<div class="stats">
      <div class="stat"><b>${r.rpp_all.toFixed(1)}</b><span>overall prices · ${rppText(r.rpp_all)}</span></div>
      <div class="stat"><b>${money(r.take_home_real)}</b><span>take-home at U.S.-average prices</span></div>
      <div class="stat"><b>${r.rpp_goods?.toFixed(1) ?? "—"}</b><span>goods</span></div>
      <div class="stat"><b>${r.rpp_housing?.toFixed(1) ?? "—"}</b><span>rent</span></div>
      <div class="stat"><b>${r.rpp_utilities?.toFixed(1) ?? "—"}</b><span>utilities</span></div>
      <div class="stat"><b>${r.rpp_other?.toFixed(1) ?? "—"}</b><span>other services</span></div>
    </div>` : `<p class="hint">BEA doesn't publish prices for this area.</p>`}
    <h4>Job market</h4>
    <div class="stats">
      <div class="stat"><b>${num(r.employment)}</b><span>people work this job here${r.lq ? ` · ${r.lq.toFixed(1)}× as common as the U.S. average` : ""}</span></div>
      <div class="stat"><b>${pct(r.unemployment_12mo_avg)}</b><span>unemployment, 12-month average</span></div>
      <div class="stat"><b class="${r.unemployment_change_1yr > 0 ? "up" : r.unemployment_change_1yr < 0 ? "down" : ""}">${pts(r.unemployment_change_1yr)}</b><span>change vs. the year before</span></div>
    </div>
    <div id="unemp-chart"></div>
    <div id="detail-jobs"><p class="hint">Loading top jobs…</p></div>
    <div class="sheet-actions">
      <button class="btn ${state.cmp.includes(code) ? "on" : "primary"}" data-cmp="${code}">${state.cmp.includes(code) ? "★ In compare (tap to remove)" : "☆ Add to compare"}</button>
      <button class="btn" data-share="${code}">Share</button>
      <button class="btn" data-save-img="${code}">Save as picture</button>
    </div>
    <div id="detail-partners" class="partners" hidden></div>`;
  // Optional labeled paid links (support.js); off unless switched on in support.json.
  const [metro, stateAbbr] = shortName(r.name).split(", "); const cityName = metro.split("-")[0];
  window.WTLSupport?.cityLinks($("#detail-partners"), { city: cityName, state: stateAbbr || "", job: state.pay === "mine" ? "" : (OCC.jobs.find((j) => j.code === state.job)?.name || "") });
  if (!dlg.open) { dlg.showModal(); document.documentElement.classList.add("locked"); }
  dlg.scrollTop = 0;

  if (!detailCache.has(code)) detailCache.set(code, getJSON(`details/${code}.json`).catch(() => null));
  const d = await detailCache.get(code);
  const box = $("#detail-jobs");
  if (!box || state.city !== code) return;
  drawUnemployment(d?.unemployment_history);
  if (!d || !d.top_paid.length) { box.innerHTML = ""; return; }
  const list = (items) => `<ul class="joblist">${items.map(([c, n, med, emp]) =>
    `<li><button class="linkish" data-job="${c}">${esc(n)}</button><span>${money(med)} · ${num(emp)} jobs</span></li>`).join("")}</ul>`;
  box.innerHTML = `<h4>Best-paid jobs here <small class="muted">(100+ workers)</small></h4>${list(d.top_paid)}
    <h4>Most common jobs here</h4>${list(d.most_common)}<p class="hint">Tap a job to rank every city for it.</p>`;
}
function payRangeHTML(r) {
  const lo = r.p25, hi = r.p75, mid = r.median;
  const mine = state.pay === "mine" ? (state.hh === "couple2" ? state.salary / 2 : state.salary) : null;
  const min = Math.min(lo, mine ?? lo) * 0.9, max = Math.max(hi, mine ?? hi) * 1.05;
  const x = (v) => ((v - min) / (max - min)) * 100;
  return `<div class="range" role="img" aria-label="Middle half of workers earn ${money(lo)} to ${money(hi)}; median ${money(mid)}">
      <div class="bar" style="left:${x(lo)}%;width:${x(hi) - x(lo)}%"></div>
      <div class="mid" style="left:calc(${x(mid)}% - 2px)"></div>
      ${mine ? `<div class="mine" style="left:calc(${x(mine)}% - 2px)" title="Your pay"></div>` : ""}
    </div>
    <div class="range-labels"><span>25th pct ${money(lo)}</span><span><b>Median ${r.topCoded ? "≥" : ""}${money(mid)}</b></span><span>75th pct ${money(hi)}</span></div>
    <p class="hint">The middle half of workers in this job here earn ${money(lo)} to ${money(hi)}${mine ? `. The dark marker is your pay${state.hh === "couple2" ? " (per person)" : ""}` : ""}.</p>`;
}
function drawUnemployment(h) {
  const box = $("#unemp-chart");
  h = h || [];
  if (!h.some((v) => v != null)) { box.innerHTML = ""; return; }
  const [y0, m0] = META.unemployment_history_start.split("-").map(Number);
  const label = (i) => { const d = new Date(y0, m0 - 1 + i, 1); return d.toLocaleString("en-US", { month: "short", year: "numeric" }); };
  const W = 640, H = 150, L = 34, R = 8, T = 10, B = 22;
  const vals = h.filter((v) => v != null);
  const lo = Math.floor(Math.min(...vals)), hi = Math.ceil(Math.max(...vals) + 0.2);
  const X = (i) => L + (i / (h.length - 1)) * (W - L - R), Y = (v) => T + (1 - (v - lo) / (hi - lo || 1)) * (H - T - B);
  let d = "", pen = false;
  h.forEach((v, i) => { if (v == null) { pen = false; return; } d += (pen ? "L" : "M") + X(i).toFixed(1) + " " + Y(v).toFixed(1); pen = true; });
  const ticks = []; for (let v = lo; v <= hi; v += Math.max(1, Math.round((hi - lo) / 3))) ticks.push(v);
  const years = []; h.forEach((_, i) => { const d0 = new Date(y0, m0 - 1 + i, 1); if (d0.getMonth() === 0) years.push([i, d0.getFullYear()]); });
  box.innerHTML = `<h4>Unemployment rate by month</h4>
    <svg class="line-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Monthly unemployment rate from ${label(0)} to ${label(h.length - 1)}">
      ${ticks.map((v) => `<line class="gridline" x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${L - 6}" y="${Y(v) + 4}" text-anchor="end">${v}%</text>`).join("")}
      ${years.map(([i, y]) => `<text x="${X(i)}" y="${H - 6}" text-anchor="middle">${y}</text>`).join("")}
      <path d="${d}" fill="none" stroke="var(--c1)" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>
      <line class="cross" x1="0" x2="0" y1="${T}" y2="${H - B}" stroke="var(--text-secondary)" stroke-width="1" vector-effect="non-scaling-stroke" visibility="hidden"/>
      <circle class="dot" r="4" fill="var(--c1)" stroke="var(--surface-1)" stroke-width="2" visibility="hidden"/>
      <rect x="${L}" y="0" width="${W - L - R}" height="${H}" fill="transparent" class="hit"/>
    </svg>
    <p class="hint">Gaps are months BLS didn't publish (October 2025, during the federal shutdown).</p>`;
  const svg = box.querySelector("svg"), cross = svg.querySelector(".cross"), dot = svg.querySelector(".dot");
  const move = (ev) => {
    const pt = ev.touches ? ev.touches[0] : ev;
    const rect = svg.getBoundingClientRect();
    const sx = ((pt.clientX - rect.left) / rect.width) * W;
    const i = Math.max(0, Math.min(h.length - 1, Math.round(((sx - L) / (W - L - R)) * (h.length - 1))));
    cross.setAttribute("x1", X(i)); cross.setAttribute("x2", X(i)); cross.setAttribute("visibility", "visible");
    if (h[i] != null) { dot.setAttribute("cx", X(i)); dot.setAttribute("cy", Y(h[i])); dot.setAttribute("visibility", "visible"); } else dot.setAttribute("visibility", "hidden");
    showTip(`<b>${label(i)}</b><br>${h[i] != null ? h[i].toFixed(1) + "% unemployed" : "Not published"}`, pt.clientX, pt.clientY);
  };
  const leave = () => { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTip(); };
  svg.addEventListener("pointermove", move);
  svg.addEventListener("pointerleave", leave);
  svg.addEventListener("touchend", leave);
}
function closeDetail() {
  const dlg = $("#detail");
  if (dlg.open) dlg.close();
  document.documentElement.classList.remove("locked");
  hideTip();
  if (state.city) { state.city = null; writeHash(); }
}

// ---------- phones: ranking settings live in a slide-up panel ----------
const PHONE = "(max-width: 760px)";
function placeFilters() {
  const body = $("#rank-body"), phone = window.matchMedia(PHONE).matches;
  const target = phone ? $("#filters-body") : $("#rank-settings");
  if (body.parentElement !== target) target.append(body);
  $("#rank-settings").classList.toggle("hidden", phone);
  if (!phone && $("#filters").open) $("#filters").close();
}
function openFilters() {
  $("#filters").showModal();
  document.documentElement.classList.add("locked");
  $("#filters").scrollTop = 0;
}
function closeFilters() {
  if ($("#filters").open) $("#filters").close();
  document.documentElement.classList.remove("locked");
}

// ---------- tooltip & toast ----------
function showTip(html, x, y) {
  const tip = $("#tip");
  tip.innerHTML = html; tip.style.display = "block";
  const w = tip.offsetWidth, hh = tip.offsetHeight;
  let left = x + 14, top = y - hh - 12;
  if (left + w > window.innerWidth - 8) left = x - w - 14;
  if (top < 8) top = y + 16;
  tip.style.left = Math.max(8, left) + "px"; tip.style.top = top + "px";
}
function hideTip() { $("#tip").style.display = "none"; }
let toastTimer;
function toast(msg) {
  let t = $("#toast");
  if (!t) { t = el("div", { id: "toast", role: "status" }); document.body.append(t); }
  t.textContent = msg; t.classList.add("show");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("show"), 2600);
}

// ---------- tabs ----------
function setView(v) {
  if (state.view !== v) track("view", { view: v });
  state.view = v;
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.view === v)));
  $("#view-list").classList.toggle("hidden", v !== "list");
  $("#view-map").classList.toggle("hidden", v !== "map");
  $("#view-compare").classList.toggle("hidden", v !== "compare");
  if (v === "map") renderMap();
  if (v === "compare") renderCompare();
  writeHash();
}

// ---------- refresh everything after a change ----------
let jobRequest = 0;
async function refresh({ reloadJob = false } = {}) {
  if (reloadJob || !JOB) {
    const id = ++jobRequest;
    document.body.classList.add("loading");
    const data = await loadJob(state.job).catch(() => null);
    document.body.classList.remove("loading");
    if (id !== jobRequest) return;
    if (!data) { toast("Couldn't load that job. Check your connection and try again."); return; }
    JOB = data;
  }
  ROWS = computeRows();
  VISIBLE = visibleRows(ROWS);
  syncControls();
  renderList();
  renderCompare();
  if (state.view === "map") renderMap();
  if (state.city && $("#detail").open) openDetail(state.city);
  writeHash();
}

// ---------- events ----------
function wire() {
  $("#group").addEventListener("change", (e) => { state.group = e.target.value; fillJobs(); refresh({ reloadJob: true }); });
  $("#job").addEventListener("change", (e) => { state.job = e.target.value; fillJobs(); refresh({ reloadJob: true }); });
  $("#household").addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    state.hh = b.dataset.v;
    refresh();
    if (state.rentsrc === "auto") toast(`Rent now uses a ${state.hh === "single" ? "1-bedroom" : "2-bedroom"} apartment`);
  });
  $("#paymode").addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    state.pay = b.dataset.v;
    refresh();
    if (state.pay === "mine" && !state.salary) $("#salary").focus();
  });
  let salaryTimer;
  $("#salary").addEventListener("input", (e) => {
    // Keep commas as the user types, without jumping the cursor to the end on iOS.
    const v = parseMoney(e.target.value);
    clearTimeout(salaryTimer);
    salaryTimer = setTimeout(() => { state.salary = v; refresh(); }, 250);
  });
  $("#salary").addEventListener("blur", (e) => { const v = parseMoney(e.target.value); if (v) e.target.value = v.toLocaleString("en-US"); });
  $("#salary").addEventListener("keydown", (e) => { if (e.key === "Enter") e.target.blur(); });
  $("#rankby").addEventListener("change", (e) => {
    state.ranks = [e.target.value, ...state.ranks.slice(1).filter((k) => k !== e.target.value)];
    refresh();
  });
  $("#also").addEventListener("click", (e) => {
    const b = e.target.closest("[data-also]"); if (!b) return;
    const k = b.dataset.also, i = state.ranks.indexOf(k);
    if (i > 0) state.ranks.splice(i, 1);
    else if (state.ranks.length < 4) state.ranks.push(k);
    else { toast("You can rank on up to 4 measures. Remove one first."); return; }
    refresh();
  });
  $("#limits").addEventListener("change", (e) => {
    const k = e.target.dataset.lim; if (!k) return;
    state.limits[k] = +e.target.value; refresh();
  });
  $("#rentsrc").addEventListener("change", (e) => { state.rentsrc = e.target.value; refresh(); });
  $("#minpop").addEventListener("change", (e) => { state.minpop = +e.target.value; refresh(); });
  let searchTimer;
  $("#search").addEventListener("input", (e) => { clearTimeout(searchTimer); searchTimer = setTimeout(() => { state.q = e.target.value; refresh(); }, 150); });
  $("#citytax").addEventListener("change", (e) => { state.citytax = e.target.checked; refresh(); });

  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => setView(b.dataset.view)));
  $("#more").addEventListener("click", () => { state.showAll = !state.showAll; renderList(); });
  // Tapping a column heading ranks by that column alone (best first), so # always matches the order.
  document.querySelectorAll("thead th[data-k]").forEach((th) => {
    const k = COL_MEASURE[th.dataset.k] || th.dataset.k;
    if (!MEASURES[k]) return;
    th.classList.add("sortable");
    th.title = "Rank by this";
    th.addEventListener("click", () => { state.ranks = [k]; refresh(); });
  });
  // One click handler for the whole page: compare stars, rows, cards, map circles and job links.
  document.addEventListener("click", (e) => {
    const t = e.target;
    const cmp = t.closest("[data-cmp]"); if (cmp) { e.stopPropagation(); toggleCompare(cmp.dataset.cmp); return; }
    const un = t.closest("[data-uncmp]"); if (un) { toggleCompare(un.dataset.uncmp); return; }
    if (t.closest("#cmp-more")) { cmpAll = !cmpAll; renderCompare(); return; }
    if (t.closest("#cmp-top")) {
      VISIBLE.slice(0, MAX_COMPARE).forEach((r) => { if (!state.cmp.includes(r.cbsa_code) && state.cmp.length < MAX_COMPARE) toggleCompare(r.cbsa_code); });
      return;
    }
    const open = t.closest("[data-open]"); if (open) { openDetail(open.dataset.open); return; }
    const job = t.closest("[data-job]");
    if (job) {
      state.job = job.dataset.job; state.group = ""; state.pay = "median";
      fillGroups(); fillJobs(); closeDetail(); setView("list");
      refresh({ reloadJob: true }); window.scrollTo({ top: $("#view-list").offsetTop - 70, behavior: "smooth" });
      return;
    }
    if (t.closest("#cols-toggle")) {
      const tbl = $("#rank-table"), all = tbl.classList.toggle("compact") === false;
      $("#cols-toggle").textContent = all ? "Show fewer columns" : "Show 5 more columns";
      return;
    }
    const row = t.closest("tr[data-cbsa], .mcard[data-cbsa], circle[data-cbsa]");
    if (row) openDetail(row.dataset.cbsa);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.matches(".mcard, circle[data-cbsa]")) openDetail(e.target.dataset.cbsa);
  });
  document.addEventListener("change", (e) => {
    if (e.target.id === "cmp-add" && e.target.value) toggleCompare(e.target.value);
  });

  // Map hover tooltips (desktop); taps open the detail sheet instead.
  $("#map").addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse") return;
    const c = e.target.closest("circle"); if (!c) { hideTip(); return; }
    const r = ROWS.find((x) => x.cbsa_code === c.dataset.cbsa);
    const M = primaryMeasure(), key = isMulti() ? "avg_place" : state.ranks[0];
    showTip(`<b>${esc(r.name)}</b><br>${esc(M.label)}: ${M.fmt(measureOf(r, key))}${r.rank ? `<br>Rank #${r.rank} of ${PASSING}` : "<br>Doesn't pass your must-haves"}`, e.clientX, e.clientY);
  });
  $("#map").addEventListener("pointerleave", hideTip);

  $("#offer-a").addEventListener("change", (e) => { offer.a = e.target.value; renderOffer(); });
  $("#offer-b").addEventListener("change", (e) => { offer.b = e.target.value; renderOffer(); });
  $("#offer-sal").addEventListener("input", (e) => { offer.sal = parseMoney(e.target.value); renderOffer(); });
  $("#offer-sal").addEventListener("blur", (e) => { const v = parseMoney(e.target.value); if (v) e.target.value = v.toLocaleString("en-US"); });
  $("#open-filters").addEventListener("click", openFilters);
  $("#filters-close").addEventListener("click", closeFilters);
  $("#filters-done").addEventListener("click", () => {
    closeFilters();
    window.scrollTo({ top: $(".tabs").offsetTop, behavior: "smooth" });
  });
  $("#filters").addEventListener("cancel", (e) => { e.preventDefault(); closeFilters(); });
  $("#filters").addEventListener("click", (e) => { if (e.target === $("#filters")) closeFilters(); });

  const dlg = $("#detail");
  $("#detail-close").addEventListener("click", closeDetail);
  // "How these numbers work" links: scroll to the explainer without touching the
  // URL hash, which holds the page's settings.
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-how]");
    if (!a) return;
    e.preventDefault();
    if (dlg.open) closeDetail();
    $("#how").scrollIntoView({ behavior: "smooth", block: "start" });
  });
  dlg.addEventListener("cancel", (e) => { e.preventDefault(); closeDetail(); });
  dlg.addEventListener("click", (e) => { if (e.target === dlg) closeDetail(); }); // tap on the dimmed backdrop
  window.addEventListener("resize", () => { if (state.view === "map") renderMap(); });
}

// ---------- start ----------
async function main() {
  readHash();
  try {
    // Start the job file at the same time as the shared data, instead of after it.
    loadJob(state.job).catch(() => {});
    [META, OCC, TAX] = await Promise.all([getJSON("metros.json"), getJSON("occupations.json"), getJSON("taxes.json")]);
  } catch (err) {
    $("#rows").innerHTML = `<tr><td colspan="13" class="empty">Couldn't load the data (${esc(err.message)}). Refresh to try again.</td></tr>`;
    $("#cards").innerHTML = `<p class="empty">Couldn't load the data. Refresh to try again.</p>`;
    return;
  }
  METROS = META.metros;
  BY_CODE = Object.fromEntries(METROS.map((m) => [m.cbsa_code, m]));
  state.cmp = state.cmp.filter((c) => BY_CODE[c]);
  if (!OCC.jobs.some((j) => j.code === state.job)) state.job = DEFAULT_JOB;
  state.group = OCC.jobs.find((j) => j.code === state.job)?.group || "";
  if (state.group === "All") state.group = "";

  document.querySelectorAll("[data-src]").forEach((s) => (s.textContent = META.sources[s.dataset.src] ?? ""));
  $("#generated").textContent = META.generated;
  placeFilters();
  window.matchMedia(PHONE).addEventListener("change", placeFilters);
  fillGroups(); fillJobs(); fillLimits(); fillOffer(); wire();
  await refresh({ reloadJob: true });
  setView(state.view);
  if (state.city && BY_CODE[state.city]) openDetail(state.city);
}
main();
