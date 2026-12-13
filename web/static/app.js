/* Masterplan frontend: talks to web/server.py. No build step. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const NS = "http://www.w3.org/2000/svg";
const state = { meta: null, site: null, options: [], cur: 0, layouts: new Set(["hierarchy", "spine", "loop", "radial"]),
  side: "west", hidden: new Set(), busy: false };

const LU_COLORS = { "Residential plots": "#1463ff", "Commercial (shops)": "#0b2f80", "Parks & open space": "#5fae6e",
  "Roads, roundabouts & parking": "#b8bdc7", "Graveyard": "#a99b84" };
const ZONE_GROUP = { park: "parks", graveyard: "utilities", religious: "civic", institutional: "civic", health: "civic",
  utility: "utilities", utility_power: "utilities" };
const icons = () => lucide.createIcons({ attrs: { "aria-hidden": "true" } });
const cr = v => (v / 1e7).toFixed(1);

/* ---------- api ---------- */
async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch (_) {}
    throw new Error(msg);
  }
  return r.json();
}

/* ---------- toasts ---------- */
function toast(msg, err) {
  const t = document.createElement("div");
  t.className = "toast" + (err ? " err" : "");
  t.innerHTML = `<i data-lucide="${err ? "circle-alert" : "circle-check"}"></i><span></span><button aria-label="Dismiss"><i data-lucide="x"></i></button>`;
  t.querySelector("span").textContent = msg;
  t.querySelector("button").onclick = () => t.remove();
  $("#toasts").append(t); icons();
  setTimeout(() => t.remove(), err ? 9000 : 4000);
}

/* ---------- svg plan ---------- */
function el(tag, attrs = {}, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.append(e);
  return e;
}
function viewBox(b, pad = 20) { return `${b[0] - pad} ${-b[3] - pad} ${b[2] - b[0] + 2 * pad} ${b[3] - b[1] + 2 * pad}`; }

function drawPlan(svg, opt, { dark = false, labels = false, plots = true } = {}) {
  svg.innerHTML = "";
  const g = opt.geometry;
  svg.setAttribute("viewBox", viewBox(state.site.bounds));
  svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
  svg.classList.toggle("dark", dark);
  const root = el("g", { transform: "scale(1,-1)" }, svg);
  el("path", { d: g.site, class: "p-site" }, root);
  const groups = {};
  for (const k of ["parks", "civic", "util"]) groups[k] = el("g", { class: "g-" + k }, root);
  for (const z of g.zones) {
    const grp = ZONE_GROUP[z.cat] === "parks" ? groups.parks : ZONE_GROUP[z.cat] === "civic" ? groups.civic : groups.util;
    const p = el("path", { d: z.d, class: "z-" + z.cat, "data-label": z.label }, grp);
    p.dataset.kind = "zone";
  }
  const roads = el("g", { class: "g-roads" }, root);
  for (const r of g.roads) el("path", { d: r.d, class: "p-road " + r.kind }, roads);
  if (plots) {
    const pg = el("g", { class: "g-plots" }, root);
    for (const p of g.plots) {
      const e = el("path", { d: p.d, class: "p-plot " + p.tags.join(" "), "data-n": p.n }, pg);
      e.dataset.kind = "plot";
    }
    const cg = el("g", { class: "g-com" }, root);
    for (const c of g.commercial) el("path", { d: c.d, class: "p-com", "data-n": c.n }, cg);
  }
  if (labels) {
    const lg = el("g", { class: "g-civic" }, svg);
    for (const z of g.zones) if (z.area > 20000 && z.label !== "Green") {
      const t = el("text", { x: z.at[0], y: -z.at[1], class: "p-label" }, lg);
      t.textContent = z.label;
    }
  }
  applyLayers();
}

function outlineSvg(svg, site, stroke = "#fff") {
  const b = site.bounds;
  svg.setAttribute("viewBox", viewBox(b, 40));
  svg.innerHTML = "";
  const d = "M" + site.outline.map(p => `${p[0]} ${-p[1]}`).join("L") + "Z";
  el("path", { d, fill: "none", stroke, "stroke-width": Math.max(b[2], b[3]) / 40, "stroke-linejoin": "round" }, svg);
}

/* ---------- layers + search ---------- */
function applyLayers() {
  for (const svg of $$("#thumb, #mini-svg, #plan-svg"))
    for (const k of ["roads", "plots", "commercial", "parks", "civic", "utilities"])
      svg.classList.toggle("hide-" + k, state.hidden.has(k));
}
$$(".layers .pill").forEach(b => b.onclick = () => {
  const k = b.dataset.layer;
  if (k === "all") state.hidden.clear();
  else state.hidden.has(k) ? state.hidden.delete(k) : state.hidden.add(k);
  $$(".layers .pill").forEach(p => {
    const on = p.dataset.layer === "all" ? state.hidden.size === 0 : !state.hidden.has(p.dataset.layer);
    p.classList.toggle("on", on); p.setAttribute("aria-pressed", on);
  });
  applyLayers();
});

$("#search").addEventListener("keydown", e => {
  if (e.key !== "Enter") return;
  const q = e.target.value.trim().toLowerCase();
  const o = state.options[state.cur];
  if (!q || !o) return;
  openPlan();
  const svg = $("#plan-svg");
  $$(".hit", svg).forEach(x => x.classList.remove("hit"));
  const hits = $$("[data-n],[data-label]", svg).filter(x =>
    String(x.dataset.n || "").toLowerCase() === q || (x.dataset.label || "").toLowerCase().includes(q));
  if (!hits.length) { toast(`Nothing matches “${e.target.value}” in this option.`, true); return; }
  hits.forEach(h => { h.classList.add("hit"); h.style.fill = "#ffd65c"; });
  zoomTo(hits[0].getBBox());
});

/* ---------- inputs ---------- */
function buildInputs() {
  const m = state.meta;
  $("#sample").innerHTML = m.samples.map(s => `<option value="${s.id}">${s.label}</option>`).join("") +
    `<option value="" disabled>Uploaded site</option>`;
  $("#layouts").innerHTML = m.layouts.map(l =>
    `<button type="button" class="chip" data-id="${l.id}" aria-pressed="true" title="${l.note}">${l.name}</button>`).join("");
  $$("#layouts .chip").forEach(c => c.onclick = () => {
    const on = c.getAttribute("aria-pressed") !== "true";
    if (!on && state.layouts.size === 1) { toast("Keep at least one layout type.", true); return; }
    c.setAttribute("aria-pressed", on); on ? state.layouts.add(c.dataset.id) : state.layouts.delete(c.dataset.id);
  });
  $("#sides").innerHTML = m.sides.map(s => `<button type="button" role="radio" data-side="${s}" aria-checked="${s === state.side}">${s}</button>`).join("");
  $$("#sides button").forEach(b => b.onclick = () => {
    state.side = b.dataset.side;
    $$("#sides button").forEach(x => x.setAttribute("aria-checked", x === b));
  });
  $("#mix").innerHTML = Object.entries(m.mixes).map(([k, v]) => `<option value="${k}">${k} (${v})</option>`).join("");
  $("#scenario").innerHTML = Object.entries(m.scenarios).map(([k, v]) => `<option value="${k}">${v}</option>`).join("");
  $("#real").onchange = e => $$("#sides button").forEach(b => b.disabled = e.target.checked);
}

async function loadSite(id, site) {
  state.site = site || await api("/api/sites/" + id);
  const s = state.site;
  $("#site-name").textContent = s.name;
  $("#site-sub").textContent = `${s.kanal} kanal · ${(s.kanal / 8).toFixed(1)} acres`;
  $("#site-tier").textContent = s.is_phs ? "PHS rules apply" : "Under 100 kanal";
  outlineSvg($("#site-outline"), s);
  const sample = s.sample;
  $("#real-wrap").hidden = !(sample && sample.real_entrance);
  $("#real").checked = false; $$("#sides button").forEach(b => b.disabled = false);
  if (sample) { state.side = sample.entrance; $$("#sides button").forEach(b => b.setAttribute("aria-checked", b.dataset.side === state.side)); }
  state.options = []; renderList(); renderOption();
}

$("#sample").onchange = e => loadSite(e.target.value).then(generate).catch(err => toast(err.message, true));
$("#upload").onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  const fd = new FormData(); fd.append("file", f);
  try {
    const s = await api("/api/sites", { method: "POST", body: fd });
    $("#sample").value = "";
    await loadSite(null, s);
    toast(`Loaded ${s.name}: ${s.kanal} kanal. Pick the entrance side, then generate.`);
  } catch (err) { toast(err.message, true); }
  e.target.value = "";
};

/* ---------- generate ---------- */
async function generate() {
  if (state.busy || !state.site) return;
  if (!state.site.is_phs) { toast(`This site is ${state.site.kanal} kanal. LDA housing scheme rules start at 100 kanal.`, true); return; }
  state.busy = true;
  const n = state.layouts.size;
  $("#go").disabled = true; $("#go span").textContent = "Generating…";
  $("#overlay").hidden = false;
  $("#overlay-text").textContent = `Laying out ${n} option${n > 1 ? "s" : ""} on ${state.site.name}…`;
  $("#opt-list").innerHTML = Array.from({ length: n }, () => `<li class="skel"></li>`).join("");
  const land = parseFloat($("#land").value);
  try {
    const r = await api("/api/generate", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ site: state.site.id, entrance: state.side, use_real_entrance: $("#real").checked,
        layouts: [...state.layouts], mixes: [$("#mix").value], scenario: $("#scenario").value,
        land_lakh_per_kanal: isNaN(land) ? null : land }) });
    state.options = r.options; state.cur = 0;
    r.skipped.forEach(s => toast("Skipped " + s, true));
    const best = r.options[0];
    toast(`${r.options.length} options ready. Best: ${best.layout_name}, ${best.summary["residential plots"]} plots, Rs ${best.summary["profit (Rs cr)"]} cr.`);
  } catch (err) {
    toast("Could not generate: " + err.message, true);
  } finally {
    state.busy = false; $("#go").disabled = false; $("#go span").textContent = "Generate options"; $("#overlay").hidden = true;
    renderList(); renderOption();
  }
}
$("#go").onclick = generate;

/* ---------- render ---------- */
function renderList() {
  const ol = $("#opt-list");
  $("#opt-count").textContent = state.options.length ? `${state.options.length} ranked` : "";
  if (!state.options.length) {
    ol.innerHTML = `<li class="empty"><i data-lucide="land-plot"></i>No options yet. Choose layout types and press Generate.</li>`;
    icons(); return;
  }
  ol.innerHTML = "";
  state.options.forEach((o, i) => {
    const li = document.createElement("li");
    li.innerHTML = `<button class="opt" aria-current="${i === state.cur}"><span class="av"><svg></svg></span>
      <span><b>${o.layout_name}</b><small>${o.summary["residential plots"]} plots · Rs ${o.summary["profit (Rs cr)"]} cr</small></span>
      <span class="rank ${o.compliant ? "" : "fail"}" title="${o.compliant ? "Passes every LDA check" : "Fails an LDA check"}">${i + 1}</span></button>`;
    li.querySelector("button").onclick = () => select(i);
    ol.append(li);
    drawPlan(li.querySelector("svg"), o, { plots: false });
  });
}

function select(i) {
  if (i < 0 || i >= state.options.length) return;
  state.cur = i;
  $$(".opt").forEach((b, j) => b.setAttribute("aria-current", j === i));
  renderOption();
}

function setNode(id, text) { $(id).textContent = text; }

function renderOption() {
  const o = state.options[state.cur];
  const s = state.site;
  setNode("#v-site", s ? `${s.kanal} kanal` : "–");
  if (!o) {
    ["#v-ent", "#v-tier", "#v-major", "#v-coll", "#v-local", "#v-roads", "#v-res", "#v-com", "#v-corner", "#v-park", "#v-score", "#plan-plots", "#money-profit"].forEach(x => setNode(x, "–"));
    $("#hero-name").textContent = "No option yet"; $("#hero-sub").textContent = "Generate to see a layout"; $("#hero-rank").textContent = "–";
    $("#lu-bar").innerHTML = ""; $("#lu-legend").innerHTML = ""; $("#checks").innerHTML = ""; $("#n-sizes").innerHTML = "";
    ["#thumb", "#mini-svg"].forEach(x => $(x).innerHTML = ""); $("#money-sub").textContent = "";
    wires(); return;
  }
  const S = o.summary, m = o.money, w = o.road_widths;
  setNode("#v-ent", o.entrance === "custom" ? "Real scheme entrance" : `${o.entrance[0].toUpperCase() + o.entrance.slice(1)} side`);
  setNode("#v-tier", (o.tier || "").replace("Private housing scheme ", "PHS "));
  setNode("#v-major", `${w.major} ft`); setNode("#v-coll", `${w.collector} ft`); setNode("#v-local", `30 to ${w.local} ft`);
  setNode("#v-roads", `${S["roads %"]}% of the site`);
  $("#hero-rank").textContent = `#${state.cur + 1} of ${state.options.length}`;
  $("#hero-name").textContent = o.layout_name + " layout";
  $("#hero-sub").textContent = `${o.layout_kind} · ${S["plots per kanal"]} plots per kanal · margin ${S["margin %"]}%`;
  $("#plan-plots").textContent = S["residential plots"]; $("#plan-plots-label").textContent = `${S["plot mix"]}`;
  $("#money-profit").textContent = cr(m.profit);
  $("#money-scn").textContent = state.meta.scenarios[m.scenario] || m.scenario;
  $("#money-sub").textContent = `Revenue Rs ${cr(m.revenue)} cr\nCost Rs ${cr(m.cost)} cr${m.land_cost_known ? "" : "\nbefore land cost"}`;
  $("#money-sub").style.whiteSpace = "pre-line";

  // land use
  const rows = o.rows.filter(r => r.pct > 0.5);
  const col = r => LU_COLORS[r.label] || ["#7f9bd9", "#e3a857", "#9a7fd1", "#d77", "#9aa"][rows.indexOf(r) % 5];
  $("#lu-bar").innerHTML = rows.map(r => `<span style="width:${r.pct}%;background:${col(r)}" title="${r.label} ${r.pct.toFixed(1)}%"></span>`).join("");
  $("#lu-legend").innerHTML = rows.slice().sort((a, b) => b.pct - a.pct).slice(0, 5)
    .map(r => `<li><i style="background:${col(r)}"></i>${r.label.replace(/ \(.*\)/, "")}<em>${r.pct.toFixed(1)}%</em></li>`).join("");

  // plots
  setNode("#v-res", `${S["residential plots"]} plots · ${S["residential %"]}%`);
  setNode("#v-com", `${S["commercial plots"]} shops`);
  setNode("#v-corner", `${m.premium_plots.corner || 0} plots`);
  setNode("#v-park", `${m.premium_plots.park_facing || 0} plots`);
  const sizes = Object.entries(o.plot_sizes).sort((a, b) => +a[0] - +b[0]);
  const max = Math.max(...sizes.map(x => x[1]));
  $("#n-sizes").innerHTML = sizes.map(([k, v]) =>
    `<div title="${v} plots of ${k} marla"><span style="height:${Math.round(32 * v / max)}px"></span>${k}M</div>`).join("");

  // checks
  const passed = o.checks.filter(c => c.ok).length;
  setNode("#v-score", `${passed} / ${o.checks.length}`);
  $("#n-score").classList.toggle("fail", passed < o.checks.length);
  $("#checks").innerHTML = o.checks.map(c => `<li class="${c.ok ? "" : "bad"}"><i data-lucide="${c.ok ? "circle-check" : "circle-x"}"></i><span>${c.text}</span></li>`).join("");

  drawPlan($("#thumb"), o, { dark: true });
  drawPlan($("#mini-svg"), o, { dark: true });
  icons(); wires();
}

/* ---------- node icons + wires ---------- */
function decorateNodes() {
  $$(".node[data-icon]").forEach(n => {
    const kids = [...n.childNodes];
    const txt = document.createElement("span"); txt.className = "txt"; kids.forEach(k => txt.append(k));
    const ic = document.createElement("span"); ic.className = "ic";
    ic.innerHTML = `<i data-lucide="${n.dataset.icon}"></i>`;
    n.append(ic, txt);
  });
}
function wires() {
  const svg = $("#wires"), box = $("#canvas").getBoundingClientRect();
  svg.innerHTML = "";
  $$("[data-from]").forEach(n => {
    const from = document.getElementById(n.dataset.from);
    if (!from) return;
    const a = from.getBoundingClientRect(), b = n.getBoundingClientRect();
    const x1 = a.left + a.width / 2 - box.left, y1 = a.bottom - box.top;
    const x2 = b.left + Math.min(40, b.width / 2) - box.left, y2 = b.top - box.top;
    const sameRow = Math.abs(a.top - b.top) < 20;
    const d = sameRow
      ? `M${a.right - box.left} ${a.top + a.height / 2 - box.top} L${b.left - box.left} ${b.top + b.height / 2 - box.top}`
      : `M${x1} ${y1} C${x1} ${y1 + 40}, ${x2} ${y2 - 40}, ${x2} ${y2}`;
    const dim = n.classList.contains("muted-node") || from.classList.contains("muted-node");
    el("path", { d, class: dim ? "dim" : "" }, svg);
  });
}
window.addEventListener("resize", () => requestAnimationFrame(wires));

/* ---------- plan viewer ---------- */
let vb = null;
function openPlan() {
  const o = state.options[state.cur];
  if (!o) { toast("Generate an option first.", true); return; }
  $("#plan-dlg-h").textContent = `${o.layout_name} layout · ${o.summary["residential plots"]} plots`;
  const svg = $("#plan-svg");
  drawPlan(svg, o, { labels: true });
  if (!$("#plan-dlg").open) $("#plan-dlg").showModal();
  fit();
}
function fit() { vb = $("#plan-svg").getAttribute("viewBox").split(" ").map(Number); setVB(); }
function setVB() { $("#plan-svg").setAttribute("viewBox", vb.join(" ")); }
function zoom(f, cx, cy) {
  cx ??= vb[0] + vb[2] / 2; cy ??= vb[1] + vb[3] / 2;
  vb = [cx - (cx - vb[0]) * f, cy - (cy - vb[1]) * f, vb[2] * f, vb[3] * f]; setVB();
}
function zoomTo(bb) {
  const s = Math.max(bb.width, bb.height) * 6 + 200;
  vb = [bb.x + bb.width / 2 - s / 2, -(bb.y + bb.height / 2) - s / 2, s, s]; setVB();
}
$("#zoom-in").onclick = () => zoom(0.7); $("#zoom-out").onclick = () => zoom(1.4); $("#zoom-fit").onclick = fit;
const stage = $("#plan-stage");
function svgPoint(e) {
  const r = stage.getBoundingClientRect(), s = Math.max(vb[2] / r.width, vb[3] / r.height);
  const ox = vb[0] + vb[2] / 2 - (r.width * s) / 2, oy = vb[1] + vb[3] / 2 - (r.height * s) / 2;
  return [ox + (e.clientX - r.left) * s, oy + (e.clientY - r.top) * s, s];
}
stage.addEventListener("wheel", e => { e.preventDefault(); const [x, y] = svgPoint(e); zoom(e.deltaY > 0 ? 1.15 : 0.87, x, y); }, { passive: false });
let drag = null;
stage.addEventListener("pointerdown", e => { drag = [e.clientX, e.clientY]; stage.classList.add("drag"); stage.setPointerCapture(e.pointerId); });
stage.addEventListener("pointerup", () => { drag = null; stage.classList.remove("drag"); });
stage.addEventListener("pointermove", e => {
  if (drag) {
    const [, , s] = svgPoint(e);
    vb[0] -= (e.clientX - drag[0]) * s; vb[1] -= (e.clientY - drag[1]) * s; drag = [e.clientX, e.clientY]; setVB();
    $("#tip").hidden = true; return;
  }
  const t = e.target, o = state.options[state.cur], tip = $("#tip");
  let html = "";
  if (t.dataset && t.dataset.kind === "plot") {
    const p = o.geometry.plots.find(p => String(p.n) === t.dataset.n);
    if (p) html = `<b>Plot ${p.n}</b><br>${p.size} marla · ${p.sqft.toLocaleString()} sq ft${p.tags.length ? "<br>" + p.tags.join(", ").replace(/_/g, " ") : ""}`;
  } else if (t.classList && t.classList.contains("p-com")) {
    const c = o.geometry.commercial.find(c => c.n === t.dataset.n);
    if (c) html = `<b>Shop ${c.n}</b><br>${c.sqft.toLocaleString()} sq ft`;
  } else if (t.dataset && t.dataset.kind === "zone") html = `<b>${t.dataset.label}</b>`;
  tip.hidden = !html;
  if (html) { const r = stage.getBoundingClientRect(); tip.innerHTML = html; tip.style.left = e.clientX - r.left + 14 + "px"; tip.style.top = e.clientY - r.top + 14 + "px"; }
});

/* ---------- compare ---------- */
function openCompare() {
  if (!state.options.length) { toast("Generate options first.", true); return; }
  const cols = ["residential plots", "commercial plots", "plots per kanal", "residential %", "parks %", "roads %", "checks passed", "revenue (Rs cr)", "profit (Rs cr)", "margin %"];
  $("#cmp-table").innerHTML = `<thead><tr><th>#</th><th style="text-align:left">Layout</th>${cols.map(c => `<th>${c}</th>`).join("")}</tr></thead><tbody>` +
    state.options.map((o, i) => `<tr data-i="${i}"><td>${i + 1}</td><td style="text-align:left">${o.layout_name}</td>${cols.map(c => `<td>${o.summary[c]}</td>`).join("")}</tr>`).join("") + "</tbody>";
  $$("#cmp-table tbody tr").forEach(r => r.onclick = () => { select(+r.dataset.i); $("#cmp-dlg").close(); });
  $("#cmp-dlg").showModal();
}

/* ---------- downloads + actions ---------- */
function download(fmt) {
  const o = state.options[state.cur];
  if (!o) { toast("Generate an option first.", true); return; }
  location.href = `/api/options/${o.id}/${fmt}`;
}
$$("a[data-fmt]").forEach(a => a.onclick = e => { e.preventDefault(); download(a.dataset.fmt); });
$("#act-pdf").onclick = () => download("pdf");
$("#act-plan").onclick = openPlan; $("#n-plan").onclick = openPlan; $("#mini").onclick = openPlan; $("#mini-fit").onclick = openPlan;
$("#act-checks").onclick = () => { const s = $("#checks-stage"); s.scrollIntoView({ behavior: "smooth", block: "center" }); $("#checks").classList.add("flash"); setTimeout(() => $("#checks").classList.remove("flash"), 1300); };
$("#mini-compare").onclick = openCompare;
$("#mini-help").onclick = () => $("#help-dlg").showModal();
$$("[data-close]").forEach(b => b.onclick = () => b.closest("dialog").close());

document.addEventListener("keydown", e => {
  if (e.target.matches("input, select, textarea") || e.metaKey || e.ctrlKey || e.altKey) return;
  if ($$("dialog[open]").length) return;
  const k = e.key.toLowerCase();
  if (k === "/") { e.preventDefault(); $("#search").focus(); }
  else if (k === "g") generate();
  else if (k === "j") select(state.cur + 1);
  else if (k === "k") select(state.cur - 1);
  else if (k === "p") openPlan();
  else if (k === "c") openCompare();
});

/* ---------- boot ---------- */
(async function boot() {
  decorateNodes(); icons();
  try {
    state.meta = await api("/api/meta");
    buildInputs();
    await loadSite(state.meta.samples[0].id);
    icons();
    generate();
  } catch (err) { toast("Could not reach the server: " + err.message, true); }
})();
