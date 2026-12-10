(function () {
  // Every number on this page comes from data.json (written by dashboard/sync.py). A null becomes "no data". Nothing is hard-coded.
  var D = window.__DATA || null, world = null, cur = null, R = {};
  var $ = function (id) { return document.getElementById(id); };
  var g = function (grp, key) { var o = D && D.groups && D.groups[grp] && D.groups[grp][key]; return o ? o.value : null; };
  var ND = "no data";
  var FM = [["reel", "Reel", "desk-reel"], ["carousel", "Carousel", "desk-carousel"], ["poster", "Poster", "desk-poster"], ["story", "Story", "desk-story"]];
  var ST = [["prompt", "Prompt"], ["render", "Render"], ["edit", "Edit"], ["final", "Final"]];
  var JOB = { t2i: "Images", i2i: "Image to image", i2v: "Video", tts: "Voice" };
  function dfmt(iso) { if (!iso) return ND; var d = new Date(iso.length <= 10 ? iso + "T00:00:00" : iso); return isNaN(d) ? ND : d.toLocaleDateString("en-GB", { day: "numeric", month: "short" }); }
  function nv(v) { return v === null || v === undefined ? ND : v; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  function build() {
    var st = g("production", "stages_by_format") || {}, plan = g("plan", "planned_by_format") || {}, modes = g("approvals", "modes") || {};
    var used = g("caps", "jobs_used"), max = g("caps", "max_jobs") || {}, waiting = g("approvals", "waiting_for_owner");
    var r = {}, missing = g("foundation", "missing") || [];
    r.library = { tag: "Brand library", title: "Brand foundation", big: nv(g("foundation", "files_present")) + (g("foundation", "files_expected") !== null ? " / " + g("foundation", "files_expected") : ""), unit: "files in place",
      rows: [["Last updated", dfmt(g("foundation", "last_updated"))], ["Missing", missing.length ? missing.join(", ") : "none"]] };
    r.plan = { tag: "Content plan", title: nv(g("plan", "month")), big: nv(g("plan", "planned_total")), unit: "posts planned",
      rows: FM.map(function (f) { return [f[1], dfmt(plan[f[0]])]; }).concat([["Plan made", dfmt(g("plan", "generated"))]]) };
    FM.forEach(function (f) {
      var s = st[f[0]] || {}, done = ST.filter(function (x) { return s[x[0]]; }).length;
      r[f[2]] = { tag: f[1] + " desk", title: f[1] + " · " + dfmt(plan[f[0]]), big: done + " / 4", unit: "stages done", status: done === 4 ? "Complete" : "In progress",
        rows: ST.map(function (x) { return [x[1], s[x[0]] ? "Done" : "Not yet"]; }) };
    });
    r.counter = { tag: "Approval gate", title: "Waiting for the owner", big: nv(waiting), unit: "items to approve",
      rows: [["Render", nv(modes.render)], ["Publish", nv(modes.publish)], ["Brand changes", nv(modes.brand_changes)], ["Blocked", g("approvals", "blocked") === null ? ND : (g("approvals", "blocked") ? "Yes" : "No")],
        ["Last run", dfmt(g("runs", "last_run_at")) + (g("runs", "last_state") ? " · " + String(g("runs", "last_state")).replace(/_/g, " ") : "")]] };
    var tu = 0, tm = 0, jrows = [];
    Object.keys(max).forEach(function (k) { if (used && used[k] !== undefined) { tu += used[k]; tm += max[k]; jrows.push([JOB[k] || k, used[k] + " of " + max[k] + (used[k] >= max[k] ? " (full)" : "")]); } else jrows.push([JOB[k] || k, ND]); });
    jrows.push(["Voice lines recorded", nv(g("caps", "voice_lines"))]); jrows.push(["Run time limit", nv(g("caps", "max_runtime_minutes")) + (g("caps", "max_runtime_minutes") ? " min" : "")]);
    r.gauge = { tag: "Job caps", title: "Jobs used this month", big: used ? tu + " / " + tm : ND, unit: "tracked jobs", rows: jrows, _tu: tu, _tm: tm };
    r.plane = { tag: "Publishing", title: "How posts go out", big: nv(modes.publish), unit: "publishing mode", rows: [["Posts planned", nv(g("plan", "planned_total"))], ["Posted status", ND], ["The pipeline posts", "never"]] };
    r.globe = { tag: "Results", title: "Instagram results", big: ND, unit: "not connected yet", rows: [["Reach", ND], ["Saves", ND], ["Followers", ND]] };
    var hp = g("health", "problems") || [], ho = g("health", "overall");
    r.health = { tag: "Health", title: "Is everything working", big: ho ? ho.toUpperCase() : ND, unit: ho ? "checked " + dfmt(g("health", "checked")) : "the health check has not run",
      rows: hp.length ? hp.map(function (p) { return [(p.level === "red" ? "Needs you: " : "Look: ") + p.area, p.message + (p.fix ? " Fix: " + p.fix : "")]; }) : [["Problems", ho ? "none" : ND], ["Checks passing", nv(g("health", "green_count"))]] };
    r.sofa = { tag: "Reviews", title: "Google reviews", big: nv(g("reviews", "count")), unit: "reviews", rows: [["Average rating", nv(g("reviews", "average_rating"))], ["Newest review", nv(g("reviews", "newest"))]] };
    return r;
  }

  function drawKpis() {
    var tu = R.gauge._tu, tm = R.gauge._tm, rows = [["Waiting for your OK", nv(g("approvals", "waiting_for_owner"))], ["Posts planned", nv(g("plan", "planned_total"))], ["Jobs used", g("caps", "jobs_used") ? tu + " of " + tm : ND], ["Google reviews", nv(g("reviews", "count"))]];
    $("kpis").innerHTML = rows.map(function (k) { return "<div class='kpi'><i></i><div><span class='label'>" + k[0] + "</span><b>" + esc(k[1]) + "</b></div></div>"; }).join("");
  }
  function drawProd() {
    var st = g("production", "stages_by_format") || {}, plan = g("plan", "planned_by_format") || {};
    $("prod").innerHTML = FM.map(function (f) {
      var s = st[f[0]] || {}, done = ST.filter(function (x) { return s[x[0]]; }).length;
      return "<div class='prow'><div><b>" + f[1] + "</b><span class='label'>due " + dfmt(plan[f[0]]) + "</span></div><div class='pills'>" +
        ST.map(function (x, i) { return "<span class='sp " + (s[x[0]] ? "ok" : "") + "'>" + (s[x[0]] ? "✓ " : "") + x[1] + "</span>"; }).join("") + "</div><div class='bar'><i style='width:" + (done * 25) + "%'></i></div></div>";
    }).join("");
  }
  function drawNeeds() {
    var w = g("approvals", "waiting_for_owner"), bl = g("approvals", "blocked"), pack = g("approvals", "pack_state");
    var txt = w === null ? "Approval status: " + ND + "." : (w ? w + " item" + (w > 1 ? "s" : "") + " waiting for your approval" + (pack ? " (" + String(pack).replace(/_/g, " ") + ")" : "") + ". " : "Nothing waiting for approval. ");
    txt += bl === null ? "" : (bl ? "Something is blocked." : "Nothing blocked.");
    var ho = g("health", "overall"), nr = (g("health", "problems") || []).filter(function (p) { return p.level === "red"; }).length;
    if (ho === "red") txt += " Health: " + nr + " thing" + (nr > 1 ? "s" : "") + " need" + (nr > 1 ? "" : "s") + " attention (open the Health chip).";
    $("tick").textContent = txt;
  }
  function drawPanel() {
    var r = R[cur]; if (!r) return;
    var h = "<div class='strip'>" + esc(r.tag) + "</div><div class='body'><h2>" + esc(r.title) + "</h2>";
    if (r.status) h += "<span class='chip " + (r.status === "Complete" ? "free" : "") + "'>" + r.status + "</span>";
    h += "<p class='big " + (String(r.big) === ND ? "nd" : "") + "'>" + esc(r.big) + "<small>" + esc(r.unit) + "</small></p><dl>";
    r.rows.forEach(function (x) { h += "<dt>" + esc(x[0]) + "</dt><dd class='" + (x[1] === ND ? "nd" : "") + "'>" + esc(x[1]) + "</dd>"; });
    $("panel").innerHTML = h + "</dl></div>";
    document.querySelectorAll("#chips button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.id === cur)); });
  }
  var recId = { map: "plan", rack: "library" }; // the 3D objects keep their own ids; records use workflow names
  function show(id, tag) {
    id = recId[id] || id;
    if (tag === "fly-end") { $("fly").setAttribute("aria-pressed", "false"); return; }
    if (!id || !R[id]) return; cur = id; drawPanel();
  }
  function ago() {
    if (!D || !D.synced_at) { $("upd").textContent = "no sync yet"; return; }
    var m = Math.max(0, Math.round((Date.now() - new Date(D.synced_at).getTime()) / 60000));
    $("upd").textContent = "updated " + (m < 1 ? "just now" : m < 60 ? m + " min ago" : Math.round(m / 60) + " h ago");
    var when = new Date(D.synced_at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    $("datanote").innerHTML = D.mode === "sample"
      ? "<b>Sample data.</b> These numbers are made up to show the look. Nothing here is from the client's files."
      : "<b>Real data from the client folder</b>, read " + when + ". Totals only, nothing is published from here. Drag to turn, scroll to zoom, right-drag to pan, click anything.";
  }
  function push() {
    if (!world) return;
    var st = g("production", "stages_by_format") || {}, used = g("caps", "jobs_used") || {}, max = g("caps", "max_jobs") || {};
    FM.forEach(function (f) { var s = st[f[0]] || {}, done = ST.filter(function (x) { return s[x[0]]; }).length; world.setStatus(f[2], done === 4 ? "free" : "busy"); });
    ["t2i", "i2i", "i2v"].forEach(function (k) { world.setGauge(k, used[k] !== undefined && max[k] ? used[k] / max[k] : 0, used[k] !== undefined && used[k] >= max[k]); });
    world.setCount("inbox", g("approvals", "waiting_for_owner") || 0);
  }
  function apply(d) { if (d) D = d; R = build(); drawKpis(); drawProd(); drawNeeds(); ago(); push(); if (!R[cur]) cur = "counter"; drawPanel(); }

  function drawGallery() {
    var G = window.__GALLERY || [];
    $("gallerywrap").hidden = !G.length; if (!G.length) return;
    $("gcount").textContent = G.length + " item" + (G.length > 1 ? "s" : "");
    $("gallery").innerHTML = G.map(function (p) {
      return "<div class='gcard'>" + (p.thumb ? "<img alt='' src='" + p.thumb + "'>" : "<div class='ph'>no preview</div>") +
        "<div class='gb'><span class='label'>" + esc(p.format) + (p.date ? " · " + esc(p.date) : "") + "</span><b>" + esc(p.title || p.format) + "</b>" +
        (p.status ? "<span class='chip " + (p.status === "Waiting for your OK" ? "" : "free") + "'>" + esc(p.status) + "</span>" : "") +
        (p.caption ? "<details><summary>Caption</summary><p>" + esc(p.caption) + "</p></details>" : "") + "</div></div>";
    }).join("");
  }
  function drawSummary() {
    var L = window.__SUMMARY || [];
    $("summary").hidden = !L.length;
    $("summary").innerHTML = L.length ? "<span class='label'>Since yesterday</span>" + L.map(function (s) { return "<span>" + esc(s) + "</span>"; }).join("") : "";
  }
  R = build();
  try { world = window.createWorld($("world"), show, { logo: "LOGO_BIG" }); } catch (e) { $("world").textContent = "3D needs WebGL."; }
  ["counter", "plan", "desk-reel", "desk-carousel", "desk-poster", "desk-story", "gauge", "library", "plane", "globe", "sofa", "health"].forEach(function (id) {
    var b = document.createElement("button"); b.type = "button"; b.dataset.id = id; b.textContent = R[id].tag; b.setAttribute("aria-pressed", "false");
    var wid = { plan: "map", library: "rack" }[id] || id;
    /* health has no 3D object */ b.onclick = function () { world && id !== "health" ? world.select(wid) : show(id); }; $("chips").appendChild(b);
  });
  if (world) world.select("counter", false);
  cur = "counter"; apply(null); drawGallery(); drawSummary();

  $("search").addEventListener("input", function () {
    var q = this.value.trim().toLowerCase();
    document.querySelectorAll("#chips button").forEach(function (b) { var r = R[b.dataset.id], hay = (r.tag + " " + r.title + " " + r.unit + " " + r.rows.join(" ")).toLowerCase(); b.hidden = !!q && hay.indexOf(q) < 0; });
  });
  $("search").addEventListener("keydown", function (e) { if (e.key === "Enter") { var b = document.querySelector("#chips button:not([hidden])"); if (b) b.click(); } });
  document.querySelectorAll("[data-speed]").forEach(function (b) { b.onclick = function () { document.querySelectorAll("[data-speed]").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); }); if (world) world.setSpeed(+b.dataset.speed); }; });
  $("night").onclick = function () { var on = this.getAttribute("aria-pressed") !== "true"; this.setAttribute("aria-pressed", String(on)); this.textContent = on ? "Day" : "Night"; $("stage").classList.toggle("night", on); if (world) world.setNight(on); };
  $("fly").onclick = function () { var on = this.getAttribute("aria-pressed") !== "true"; this.setAttribute("aria-pressed", String(on)); if (world) { on ? world.flyThrough() : (world.stopFly(), world.home()); } };
  $("home").onclick = function () { if (world) { world.stopFly(); world.home(); } $("fly").setAttribute("aria-pressed", "false"); };

  // real clock; the sync file is re-read every minute when the page is served next to data.json (the embedded snapshot is used otherwise)
  setInterval(function () { $("clock").textContent = new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }); ago(); }, 1000);
  function poll() { if (location.protocol === "file:") return; try { fetch("data.json?" + Date.now(), { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (j && j.groups) apply(j); }).catch(function () { }); } catch (e) { } }
  poll(); setInterval(poll, 60000);
})();
