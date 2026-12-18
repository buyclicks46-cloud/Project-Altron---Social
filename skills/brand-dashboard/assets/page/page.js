(function () {
  // Every number on this page comes from data.json (written by dashboard/sync.py). A null becomes "no data". Nothing is hard-coded.
  var D = window.__DATA || null, world = null, cur = null, R = {};
  var $ = function (id) { return document.getElementById(id); };
  var g = function (grp, key) { var o = D && D.groups && D.groups[grp] && D.groups[grp][key]; return o ? o.value : null; };
  var ND = "no data";
  var FM = [["reel", "Reel", "desk-reel"], ["carousel", "Carousel", "desk-carousel"], ["poster", "Poster", "desk-poster"], ["story", "Story", "desk-story"]];
  var ST = [["prompt", "Prompt"], ["render", "Render"], ["edit", "Edit"], ["final", "Final"]];
  var JOB = { t2i: "Images", i2i: "Image to image", i2v: "Video", tts: "Voice", stt: "Speech to text", sound: "Sound effects", scrape: "Data pulls" };
  function dfmt(iso) { if (!iso) return ND; var d = new Date(iso.length <= 10 ? iso + "T00:00:00" : iso); return isNaN(d) ? ND : d.toLocaleDateString("en-GB", { day: "numeric", month: "short" }); }
  function nv(v) { return v === null || v === undefined ? ND : v; }
  // the queue from the creatives folder stands in when there is no review pack
  function waitN() { var w = g("approvals", "waiting_for_owner"), q = g("work", "queue"); return w !== null ? w : (q ? q.length : null); }
  function since(iso) {
    if (!iso) return ND; var m = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
    return m < 1 ? "just now" : m < 60 ? m + " min ago" : m < 1440 ? Math.round(m / 60) + " h ago" : Math.round(m / 1440) + " day" + (m < 2880 ? "" : "s") + " ago";
  }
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
    var sd = 0, mrows = FM.map(function (f) { var s = st[f[0]] || {}, n = ST.filter(function (x) { return s[x[0]]; }).length; sd += n; return [f[1], n + " of 4 stages"]; });
    r.making = { tag: "Making", title: "Posts being made", big: sd + " / 16", unit: "stages done across 4 formats", rows: mrows };
    r.counter = { tag: "Approval gate", title: "Waiting for the owner", big: nv(waitN()), unit: "items to approve",
      rows: [["Render", nv(modes.render)], ["Publish", nv(modes.publish)], ["Brand changes", nv(modes.brand_changes)], ["Blocked", g("approvals", "blocked") === null ? ND : (g("approvals", "blocked") ? "Yes" : "No")],
        ["Last run", dfmt(g("runs", "last_run_at")) + (g("runs", "last_state") ? " · " + String(g("runs", "last_state")).replace(/_/g, " ") : "")]] };
    var tu = 0, tm = 0, jrows = [];
    Object.keys(max).forEach(function (k) { if (used && used[k] !== undefined) { tu += used[k]; tm += max[k]; jrows.push([JOB[k] || k, used[k] + " of " + max[k] + (used[k] >= max[k] ? " (full)" : "")]); } else jrows.push([JOB[k] || k, ND]); });
    jrows.push(["Voice lines recorded", nv(g("caps", "voice_lines"))]); jrows.push(["Run time limit", nv(g("caps", "max_runtime_minutes")) + (g("caps", "max_runtime_minutes") ? " min" : "")]);
    r.gauge = { tag: "Job caps", title: "Jobs used this month", big: used ? tu + " / " + tm : ND, unit: "tracked jobs", rows: jrows, _tu: tu, _tm: tm };
    r.plane = { tag: "Publishing", title: "How posts go out", big: nv(modes.publish), unit: "publishing mode", rows: [["Posts planned", nv(g("plan", "planned_total"))], ["Posted status", ND], ["The pipeline posts", "never"]] };
    var top = (g("results", "top") || [])[0];
    r.globe = { tag: "Results", title: "Instagram results", big: g("results", "usual_views") === null ? ND : g("results", "usual_views"), unit: g("results", "pulled") ? "usual views per reel" : "not connected yet",
      rows: [["Followers", nv(g("results", "followers"))], ["Strong reels (1.5× or more)", nv(g("results", "strong"))], ["Weak reels (half or less)", nv(g("results", "weak"))],
        ["Best reel", top ? top.times + "× · " + top.title : ND], ["Numbers from", dfmt(g("results", "pulled"))]] };
    var hp = g("health", "problems") || [], ho = g("health", "overall");
    r.health = { tag: "Health", title: "Is everything working", big: ho ? ho.toUpperCase() : ND, unit: ho ? "checked " + dfmt(g("health", "checked")) : "the health check has not run",
      rows: hp.length ? hp.map(function (p) { return [(p.level === "red" ? "Needs you: " : "Look: ") + p.area, p.message + (p.fix ? " Fix: " + p.fix : "")]; }) : [["Problems", ho ? "none" : ND], ["Checks passing", nv(g("health", "green_count"))]] };
    r.sofa = { tag: "Reviews", title: "Google reviews", big: nv(g("reviews", "count")), unit: "reviews", rows: [["Average rating", nv(g("reviews", "average_rating"))], ["Newest review", nv(g("reviews", "newest"))]] };
    return r;
  }

  // ---------------------------------------------------------------- small builders
  var IC = { ok: "M20 6 9 17l-5-5", plan: "M8 4h8v3H8zM6 6h12v15H6zM9 12h6M9 16h4", send: "M22 2 11 13M22 2l-7 20-4-9-9-4z", users: "M16 19v-1a4 4 0 0 0-8 0v1M12 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM20 19v-1a3 3 0 0 0-3-3M17 5a3 3 0 0 1 0 6",
    eye: "M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z", up: "M4 17l6-6 4 4 6-6M14 9h6v6", down: "M4 7l6 6 4-4 6 6M14 15h6V9", cpu: "M7 7h10v10H7zM9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4",
    clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3 2", sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4", moon: "M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" };
  function ic(k) { return "<svg class='i' viewBox='0 0 24 24'><path d='" + IC[k] + "'/></svg>"; }
  function met(icon, label, val, badge, brand, ctx, extra) {
    return "<div class='card tile' data-s><div class='ico" + (brand ? "" : " g2") + "'>" + ic(icon) + "</div><div class='tx'><div class='lbl'>" + esc(label) + "</div><div class='val" + (val === ND ? " nd" : "") + "'>" + esc(val) + (badge || "") + "</div>" +
      (ctx ? "<div class='ctx'>" + esc(ctx) + "</div>" : "") + "</div>" + (extra || "") + "</div>";
  }
  // mini bar chart for a tile: hi marks bars at or above a line (the brand's usual)
  function spark(vals, line) {
    if (!vals || vals.length < 2) return "";
    var mx = Math.max.apply(null, vals.concat([line || 0])) || 1, w = 6, gap = 3, h = 34;
    return "<svg class='sp spark' width='" + vals.length * (w + gap) + "' height='" + h + "' aria-hidden='true'>" + vals.map(function (v, i) {
      var bh = Math.max(2, Math.round(v / mx * h)); return "<rect class='" + (line && v >= line ? "hi" : "") + "' x='" + i * (w + gap) + "' y='" + (h - bh) + "' width='" + w + "' height='" + bh + "' rx='1.5'/>";
    }).join("") + "</svg>";
  }
  function dl(text, cls) { return " <span class='dl " + (cls || "") + "'>" + esc(text) + "</span>"; }
  function bd(text, cls) { return "<span class='bd " + (cls || "") + "'>" + esc(text) + "</span>"; }
  var STC = { "Learned": "ok", "Posted": "ok", "Ready to post": "ok", "Waiting for your OK": "warn", "Being made": "br", "Idea": "" };
  var today = function () { var d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
  var thumbs = {}; (window.__GALLERY || []).forEach(function (p) { if (p.thumb) thumbs[(p.title || "").toLowerCase()] = p.thumb; });
  function thumb(p) { var t = thumbs[(p.title || "").toLowerCase()]; return "<span class='th'>" + (t ? "<img alt='' src='" + t + "'>" : esc((p.type || "").slice(0, 4))) + "</span>"; }
  function empty(msg) { return "<p class='nd'>" + esc(msg) + "</p>"; }

  // ---------------------------------------------------------------- dashboard
  function monthPosts() {
    var L = g("plan", "schedule") || [], m = today().slice(0, 7);
    return L.filter(function (p) { return (p.date || "").slice(0, 7) === m; });
  }
  function drawMets() {
    var w = waitN(), ms = monthPosts(), posted = ms.filter(function (p) { return p.status === "Posted"; }).length;
    var fol = g("results", "followers"), fpd = g("results", "followers_per_day"), pulled = g("results", "pulled"), age = pulled ? Math.round((Date.now() - new Date(pulled + "T00:00:00")) / 864e5) : null;
    var q = g("work", "queue") || [], oldest = q.reduce(function (a, x) { return !a || (x.since && x.since < a) ? x.since : a; }, null);
    var rec = g("results", "recent") || [], usual = g("results", "usual_views"), strong = rec.filter(function (r) { return (r.times || 0) >= 1.5; }).length;
    var pc = ms.length ? Math.round(posted / ms.length * 100) : 0;
    $("mets").innerHTML =
      met("ok", "Waiting for your OK", nv(w), w ? dl("oldest " + since(oldest), "down") : w === 0 ? dl("all clear") : "", true, w ? "Nothing posts until you say OK" : "Nothing is waiting for you") +
      met("send", "Posted this month", ms.length ? posted : ND, ms.length ? dl(posted + " of " + ms.length, posted ? "" : "flat") : "", true, nv(g("plan", "planned_total")) + " planned for " + nv(g("plan", "month")),
        ms.length ? "<div class='line'><i style='width:" + pc + "%'></i></div>" : "") +
      met("eye", "Usual views per reel", nv(usual), rec.length ? dl(strong + " strong", strong ? "" : "flat") : "", false,
        fol !== null ? fol + " followers" + (fpd !== null ? ", " + (fpd >= 0 ? "+" : "") + fpd + " a day" : "") + (age > 7 ? " · " + age + " days old" : "") : "numbers from " + dfmt(pulled), spark(rec.map(function (r) { return r.views; }), usual));
  }
  function chart(id) {
    var L = g("results", "recent"), usual = g("results", "usual_views");
    if (!L || !L.length) { $(id).innerHTML = empty(ND + ": no Instagram numbers pulled yet."); return; }
    var W = 640, H = 230, P = { l: 34, r: 8, t: 10, b: 26 }, max = Math.max.apply(null, L.map(function (r) { return r.views; }).concat([usual || 0])) * 1.1 || 1;
    var bw = (W - P.l - P.r) / L.length, y = function (v) { return P.t + (H - P.t - P.b) * (1 - v / max); }, s = "";
    for (var i = 0; i <= 4; i++) { var v = Math.round(max * i / 4); s += "<line class='gl' x1='" + P.l + "' x2='" + (W - P.r) + "' y1='" + y(v) + "' y2='" + y(v) + "'/><text class='ax' x='" + (P.l - 6) + "' y='" + (y(v) + 4) + "' text-anchor='end'>" + v + "</text>"; }
    L.forEach(function (r, i) {
      var x = P.l + i * bw + bw * .2, h = H - P.b - y(r.views);
      s += "<rect class='bar" + ((r.times || 0) < 1 ? " lo" : "") + "' x='" + x + "' y='" + y(r.views) + "' width='" + bw * .6 + "' height='" + Math.max(h, 1) + "' rx='4'><title>" + esc(dfmt(r.date) + ": " + r.views + " views, " + r.times + "× usual") + "</title></rect>" +
        "<text class='ax' x='" + (x + bw * .3) + "' y='" + (H - 8) + "' text-anchor='middle'>" + esc(dfmt(r.date)) + "</text>";
    });
    if (usual) s += "<line class='us' x1='" + P.l + "' x2='" + (W - P.r) + "' y1='" + y(usual) + "' y2='" + y(usual) + "'/>";
    $(id).innerHTML = "<svg viewBox='0 0 " + W + " " + H + "' preserveAspectRatio='none' role='img' aria-label='Views per reel'>" + s + "</svg><div class='legend'><span><i></i>at or above usual</span><span><i class='lo'></i>below usual</span><span><i class='us'></i>usual: " + nv(usual) + " views</span></div>";
    if (id === "chart") $("chsub").textContent = "Last " + L.length + " reels · numbers from " + dfmt(g("results", "pulled"));
  }
  function drawTarget() {
    var ms = monthPosts(), n = ms.length, posted = ms.filter(function (p) { return p.status === "Posted"; }).length,
      made = ms.filter(function (p) { return p.status !== "Idea"; }).length, pc = n ? Math.round(posted / n * 100) : 0;
    var r = 120, len = Math.PI * r, arc = "M 30 150 A " + r + " " + r + " 0 0 1 270 150";
    var svg = "<svg viewBox='0 0 300 160' aria-hidden='true'><path d='" + arc + "' fill='none' stroke='var(--g100)' stroke-width='22' stroke-linecap='round'/><path d='" + arc + "' fill='none' stroke='var(--brand)' stroke-width='22' stroke-linecap='round' stroke-dasharray='" + (len * pc / 100) + " " + len + "'/></svg>";
    var mon = new Date().toLocaleDateString("en-GB", { month: "long" });
    $("target").innerHTML = "<div class='in'><div class='ch'><div><h3>Monthly target</h3><p>Posts dated this month that went out</p></div></div>" +
      (n ? "<div class='gauge'>" + svg + "<div class='v'>" + pc + "%</div></div>" + bd(posted + " of " + n + " posted", pc >= 50 ? "ok" : "warn") +
        "<p class='msg'>" + (n - posted ? n - posted + " post" + (n - posted > 1 ? "s" : "") + " left for " + mon + ". " : "Everything dated for " + mon + " is out. ") + (waitN() ? waitN() + " wait for your OK." : "") + "</p>"
        : "<p class='msg nd'>" + ND + ": no posts dated this month.</p>") + "</div>" +
      "<div class='strip3'><div><span>Dated</span><b>" + (n || ND) + "</b></div><div><span>Made</span><b>" + (n ? made : ND) + "</b></div><div><span>Posted</span><b>" + (n ? posted : ND) + "</b></div></div>";
  }
  function queueTable(Q, lim) {
    if (!Q) return empty(ND);
    if (!Q.length) return "<p>Nothing is waiting for you.</p>";
    return "<table><thead><tr><th>Post</th><th>Format</th><th>Ready since</th><th>Status</th></tr></thead><tbody>" + Q.slice(0, lim || 99).map(function (q) {
      return "<tr data-s><td><div class='pc'>" + thumb(q) + "<div><b title='" + esc(q.title || q.id) + "'>" + esc(q.title || q.id) + "</b><small>" + esc(q.id) + "</small></div></div></td><td class='mut'>" + esc(q.type) + "</td><td class='mut'>" + since(q.since) + "</td><td>" + bd("Waiting for your OK", "warn") + "</td></tr>";
    }).join("") + "</tbody></table>";
  }
  function postsTable(P, lim, full) {
    if (!P) return empty(ND + ": no posts found yet.");
    return "<table><thead><tr><th>Post</th><th>" + (full ? "Steps" : "Progress") + "</th><th>Changed</th><th>Status</th></tr></thead><tbody>" + P.slice(0, lim || 99).map(function (p) {
      var n = p.steps.length, done = p.steps.filter(function (x) { return x.state !== "todo"; }).length, pc = Math.round(done / n * 100);
      var st = p.posted ? bd("Posted " + dfmt(p.posted), "ok") : p.next === "Your OK" ? bd("Waiting for your OK", "warn") : bd(p.next ? "Next: " + p.next : "Done", "br");
      var prog = full ? "<div class='steps'>" + p.steps.map(function (x) { return "<span class='sp2 " + (x.state === "done" ? "ok" : x.state === "skipped" ? "skip" : "") + "' title='" + (x.state === "skipped" ? "no file for this step: skipped" : x.state) + "'>" + (x.state === "done" ? "✓ " : "") + esc(x.name) + "</span>"; }).join("") + "</div>"
        : "<div class='pbar' role='img' aria-label='" + pc + "% done'><i style='width:" + pc + "%'></i></div><small class='mut'>" + done + " of " + n + " steps</small>";
      return "<tr data-s><td><div class='pc'>" + thumb(p) + "<div><b title='" + esc(p.title || p.id) + "'>" + esc(p.title || p.id) + "</b><small>" + esc(p.id) + " · " + esc(p.type) + "</small></div></div></td><td>" + prog + "</td><td class='mut'>" + since(p.last_change) + "</td><td>" + st + "</td></tr>";
    }).join("") + "</tbody></table>";
  }
  function agentsList(A) {
    if (!A) return empty(ND + ": no AI job log yet.");
    var mx = Math.max.apply(null, A.map(function (a) { return a.week; }).concat([1]));
    return A.map(function (a) {
      var on = a.last_at && Date.now() - new Date(a.last_at).getTime() < 10 * 60000; // a job in the last 10 minutes counts as working now
      return "<div class='r' data-s><span><b>" + esc(a.name) + "</b><br>" + (on ? "<span class='on-now'><i></i>working now</span>" : "<small class='mut'>last job " + since(a.last_at) + "</small>") + "</span><div class='pbar'><i style='width:" + Math.round(a.week / mx * 100) + "%'></i></div><span class='n'><strong>" + a.week + "</strong> this week · " + a.today + " today" + (a.failed_week ? " · " + a.failed_week + " failed" : "") + "</span></div>";
    }).join("");
  }
  function calList(lim) {
    var L = g("plan", "schedule"), t = today();
    if (!L || !L.length) return empty(ND + ": no dated posts in the content calendar.");
    var from = new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10), rows = L.filter(function (p) { return p.date >= (lim ? t : from); });
    if (!rows.length) rows = L.slice(-6);
    return rows.slice(0, lim || 99).map(function (p) {
      var d = new Date(p.date + "T00:00:00");
      return "<div class='li" + (p.date < t ? " past" : "") + "' data-s><div class='day" + (p.date === t ? " today" : "") + "'><small>" + d.toLocaleDateString("en-GB", { weekday: "short" }) + "</small><b>" + d.getDate() + "</b><small>" + d.toLocaleDateString("en-GB", { month: "short" }) + "</small></div><div class='t'><b>" + esc(p.title || p.id) + "</b><small>" + esc(p.type || "") + " · " + esc(p.id || "") + "</small></div>" + (p.status ? bd(p.status, STC[p.status]) : "") + "</div>";
    }).join("");
  }
  function bestTip() {
    var bh = g("results", "best_hour"), bo = D && D.groups.results && D.groups.results.best_hour;
    return bh ? "<div class='tip'><b>Best time: " + String(bh.hour).padStart(2, "0") + ":00.</b> Reels posted at this hour got " + bh.times + "× your usual views (" + bh.posts + " reels). A suggestion only: nothing is moved or posted.</div>"
      : "<div class='tip'><b>Best time:</b> " + ND + (bo && bo.note ? ", " + esc(bo.note) : "") + ".</div>";
  }

  // ---------------------------------------------------------------- the content factory
  var ROOMTXT = { "Planned": ["Idea and script", ""], "Being made": ["Voice, pictures, edit", ""], "Your OK": ["Only you open this", "you"], "Ready to post": ["Every gate checked", ""], "Posted": ["Out on Instagram", ""], "Learned": ["Results are in", ""] };
  function drawFloor() {
    var R0 = g("factory", "rooms");
    $("floor").innerHTML = R0 ? R0.map(function (r) {
      var t = ROOMTXT[r.name] || ["", ""];
      return "<a class='room" + (r.name === "Your OK" && r.count ? " hot" : "") + "' href='#" + (r.name === "Your OK" || r.name === "Ready to post" ? "approvals" : r.name === "Learned" ? "results" : "posts") + "'><div class='k'>" + esc(r.name) + (t[1] ? "<em class='you'>you</em>" : "<em>AI</em>") + "</div><b>" + r.count + "</b><small>" + esc(t[0]) + "</small></a>";
    }).join("") : "<div class='cb'>" + empty(ND + ": no posts found yet.") + "</div>";
  }
  function initials(id) { var m = String(id || "").match(/^([a-z])[a-z]*-?(\d+)/i); return m ? m[1] + m[2] : String(id || "?").slice(0, 2); }
  function drawActivity() {
    var A = g("factory", "activity");
    $("act").innerHTML = A ? A.slice(0, 6).map(function (a) {
      return "<div class='li' data-s><span class='ini " + esc(a.kind) + "'>" + esc(initials(a.id)) + "</span><div class='t'><b>" + esc(a.id) + " " + esc(a.what) + "</b><small>" + esc(a.type) + " · " + since(a.at) + "</small></div></div>";
    }).join("") : empty(ND + ": nothing has happened yet.");
  }
  function trendRows(lim) {
    var T = g("factory", "trends");
    if (!T) return empty(ND + ": " + ((D.groups.factory || {}).trends || {}).note);
    return T.slice(0, lim).map(function (t) {
      return "<div class='bars'><div class='r' data-s><span title='" + esc(t.topic) + "'>" + esc(t.topic) + "</span><div class='pbar'><i class='" + (t.score >= 70 ? "" : "g2") + "' style='width:" + t.score + "%'></i></div><span class='n'><strong>" + t.score + "</strong> · " + t.stories + " today</span></div></div>";
    }).join("");
  }
  function drawTrends() {
    var T = g("factory", "trends"), when = g("factory", "trends_checked");
    $("dtrend").innerHTML = trendRows(4); $("dtrsub").textContent = when ? "Checked " + since(when) : "What the news talks about today";
    $("trsub").textContent = when ? "Checked " + dfmt(when) + " " + when.slice(11, 16) + " from Google News. To refresh: run the trend radar again." : "Run scripts/trend_radar.py once with the brand's topics.";
    $("trends").innerHTML = T ? "<table><thead><tr><th>Topic</th><th>Score</th><th>Stories today</th><th>Speed</th><th>Sites</th><th>Top story</th></tr></thead><tbody>" + T.map(function (t) {
      return "<tr data-s><td><b>" + esc(t.topic) + "</b></td><td>" + bd(t.score, t.score >= 70 ? "ok" : t.score >= 40 ? "warn" : "") + "</td><td class='mut'>" + t.stories + "</td><td class='mut'>" + esc(t.speed) + "</td><td class='mut'>" + t.sites + "</td><td><small style='color:var(--text2)'>" + esc(t.story) + "</small></td></tr>";
    }).join("") + "</tbody></table>" : "<div class='cb'>" + empty(ND + ": the trend radar has not run.") + "</div>";
  }
  function hookRows(H, lim) {
    if (!H) return empty(ND + ": no hook patterns with results yet.");
    var mx = Math.max.apply(null, H.map(function (h) { return h.won + h.lost; }).concat([1]));
    return "<div class='bars'>" + H.slice(0, lim).map(function (h) {
      var n = h.won + h.lost;
      return "<div class='r' data-s><span>" + esc(h.pattern) + "</span><div class='pbar'><i style='width:" + Math.round(h.won / mx * 100) + "%'></i></div><span class='n'>" + (n ? "won <strong>" + h.won + "</strong> of " + n : "not posted yet") + (h.planned ? " · " + h.planned + " planned" : "") + "</span></div>";
    }).join("") + "</div>";
  }
  function drawLearn() {
    var H = g("factory", "hooks"), L = g("factory", "lessons");
    $("dlearn").innerHTML = hookRows(H && H.filter(function (h) { return h.won + h.lost; }), 4) + "<div class='tip'><b>One reel is not a trend.</b> Wait for 3 of the same kind before changing course.</div>";
    $("hooks").innerHTML = hookRows(H, 12);
    $("lessons").innerHTML = L ? L.map(function (l) { return "<div class='li' data-s><span class='bd br'>" + esc(l.id) + "</span><div class='t'><b>" + esc(l.rule) + "</b></div>" + bd(l.state.replace(/-/g, " "), /trying/.test(l.state) ? "warn" : "ok") + "</div>"; }).join("")
      : empty(ND + ": no corrections turned into rules yet. Tell Claude what to change on a post and it becomes a rule after your yes.");
  }
  // OK / STOP / PAUSE: the page never posts. A button copies the message; the owner sends it to Claude, who checks the 5 gates again.
  function say(word, id) {
    var msg = word + (id ? " " + id : "") + (word === "OK" ? ": post this exact file and caption at its slot." : word === "STOP" ? ": do not post this. Tell me what to change." : word === "PAUSE" ? ": stop all posting until I say RESUME." : ": posting can go on.");
    var done = function () { var t = $("toast"); t.textContent = "Copied: \"" + msg + "\". Send it to Claude in the chat."; t.hidden = false; clearTimeout(t._h); t._h = setTimeout(function () { t.hidden = true; }, 4200); };
    try { navigator.clipboard.writeText(msg).then(done, done); } catch (e) { done(); }
  }
  document.addEventListener("click", function (e) { var b = e.target.closest("[data-say]"); if (b) say(b.dataset.say, b.dataset.id); });
  function gateRows(G) {
    return G.map(function (x) { return "<div class='gate'><span class='gi " + (x.ok === true ? "ok" : x.ok === false ? "no" : "") + "'>" + (x.ok === true ? "✓" : x.ok === false ? "✕" : "–") + "</span><b>" + esc(x.name) + "</b><small>" + esc(x.why) + "</small></div>"; }).join("");
  }
  function drawWaits() {
    var W = g("factory", "gates"), forw = g("factory", "gates_for");
    if (!W) { $("waits").innerHTML = "<div class='card'><div class='cb'>" + empty(ND + ": no approval files yet.") + "</div></div>"; return; }
    $("waits").innerHTML = (forw === "last post" ? "<div class='note'><b>Nothing waits for you.</b> The gates below are from the last post that went out.</div>" : "") + W.map(function (w) {
      var pass = w.gates.filter(function (x) { return x.ok === true; }).length;
      return "<div class='card wcard' data-s><div class='wh'>" + thumb(w) + "<div class='t'><b>" + esc(w.title || w.id) + "</b><small>" + esc(w.id) + " · " + esc(w.type) + "</small></div>" + bd(w.ready ? "All 5 gates say yes" : pass + " of 5 gates", w.ready ? "ok" : "warn") + "</div>" +
        "<div class='wb'>" + gateRows(w.gates) + "</div>" + (w.room === "Posted" || w.room === "Learned" ? "" : "<div class='wf'><button type='button' class='btn ok sm' data-say='OK' data-id='" + esc(w.id) + "'>OK " + esc(w.id) + "</button><button type='button' class='btn stop sm' data-say='STOP' data-id='" + esc(w.id) + "'>STOP " + esc(w.id) + "</button><a class='btn sm' href='#creatives'>See the file</a></div>") + "</div>";
    }).join("");
  }
  function drawChecks() {
    var C = g("factory", "checks"), Q = g("factory", "qa");
    var rounds = C ? C.reduce(function (a, c) { return a + c.rounds; }, 0) : null, fixed = C ? C.reduce(function (a, c) { return a + c.fixed; }, 0) : null;
    $("qmets").innerHTML = met("ok", "Copy passed first time", Q ? Q.first_time + " of " + Q.reviewed : ND, "", true, Q ? "batch of " + dfmt(Q.batch) + " · " + Q.revised + " rewritten first" : "no QA gate log yet") +
      met("eye", "Checker rounds", nv(rounds), "", true, C ? "on " + C.length + " posts" : "no checker reports yet") +
      met("down", "Problems fixed before you saw them", nv(fixed), "", false, "a round that had to be fixed and run again") +
      met("plan", "Most common miss", Q && Q.top_fail ? Q.top_fail.split(" ")[0] : ND, "", false, Q && Q.top_fail ? Q.top_fail.split(" ").slice(1).join(" ") : "");
    $("checks").innerHTML = C ? "<table><thead><tr><th>Post</th><th>Copy score</th><th>Checker rounds</th><th>Last result</th><th>Where</th></tr></thead><tbody>" + C.map(function (c) {
      var dots = c.history.map(function (h) { return "<i class='" + (h.blocking ? "bad" : /PASS|CONFIRMED/.test(h.verdict) && !/FLAG/.test(h.verdict) ? "ok" : "warn") + "' title='" + esc(dfmt(h.date) + ": " + h.verdict + (h.blocking ? ", " + h.blocking + " to fix" : "")) + "'></i>"; }).join("");
      var L = c.last;
      return "<tr data-s><td><div class='pc'>" + thumb(c) + "<div><b title='" + esc(c.title) + "'>" + esc(c.title) + "</b><small>" + esc(c.id) + " · " + esc(c.type) + "</small></div></div></td><td>" + (c.qa === null ? "<span class='nd'>" + ND + "</span>" : bd(c.qa + " / 25", c.qa_pass ? "ok" : "bad")) + "</td>" +
        "<td><span class='rnd'>" + dots + "</span> <small class='mut'>" + c.rounds + (c.fixed ? " · " + c.fixed + " fixed" : "") + "</small></td><td>" + (L ? bd(L.verdict, L.blocking ? "bad" : /PASS|CONFIRMED/.test(L.verdict) && !/FLAG/.test(L.verdict) ? "ok" : "warn") + " <small class='mut'>" + dfmt(L.date) + "</small>" : "<span class='nd'>" + ND + "</span>") + "</td><td>" + bd(c.room, STC[c.room]) + "</td></tr>";
    }).join("") + "</tbody></table>" : "<div class='cb'>" + empty(ND + ": no copy scores or checker reports yet.") + "</div>";
  }
  function drawColours() {
    var P = g("brand", "palette"), H = g("brand", "harmony"), use = g("brand", "harmony_in_use"), m = g("brand", "model");
    $("palsub").textContent = P ? "Palette model: " + (m === "full_six" ? "all six colours" : m === "core_and_shades" ? "3 core colours and their shades" : nv(m)) : ND;
    $("pal").innerHTML = P ? P.map(function (c) { return "<div class='sw'><i style='background:" + esc(c.hex) + "'></i><div><b>" + esc(c.slot) + "</b><span>" + esc(c.hex) + "</span></div></div>"; }).join("") : empty(ND + ": no palette file.");
    $("harm").innerHTML = H ? "<div class='mut' style='margin-bottom:4px'>Colour harmony: 3 options from the logo and the brand's personality. To switch, tell Claude the option number.</div>" + H.map(function (o) {
      return "<div class='opt' data-s><div><b>Option " + o.option + (use === o.option ? " · in use" : "") + "</b><small>" + esc(o.mood) + " mood · " + esc(o.scheme.replace(/_/g, " ")) + "</small></div><div class='mini'>" + o.hexes.map(function (h) { return "<i style='background:" + esc(h) + "' title='" + esc(h) + "'></i>"; }).join("") + "</div></div>";
    }).join("") : "";
  }

  // ---------------------------------------------------------------- other pages
  function drawResults() {
    var pulled = g("results", "pulled");
    $("rsub").textContent = pulled ? "Numbers from the Instagram pull of " + dfmt(pulled) : "No Instagram numbers pulled yet";
    var age = pulled ? Math.round((Date.now() - new Date(pulled + "T00:00:00")) / 864e5) : null, fpd = g("results", "followers_per_day");
    $("rmets").innerHTML = met("users", "Followers", nv(g("results", "followers")), fpd !== null ? bd((fpd >= 0 ? "+" : "") + fpd + " a day", "ok") : age > 7 ? bd(age + " days old", "bad") : "", true) +
      met("eye", "Usual views per reel", nv(g("results", "usual_views")), bd(nv(g("results", "reels")) + " reels", "")) +
      met("up", "Strong reels", nv(g("results", "strong")), dl("1.5× or more"), true) + met("down", "Weak reels", nv(g("results", "weak")), dl("half or less", "down"), false);
    chart("chart2");
    var T = g("results", "top");
    $("top").innerHTML = T ? T.map(function (t) { return "<div class='li' data-s><div class='t'><b>" + esc(t.title) + "</b><small>" + t.views + " views · " + nv(t.saves) + " saves · " + nv(t.shares) + " shares · " + dfmt(t.date) + "</small></div>" + bd(t.times + "×", t.times >= 1.5 ? "ok" : "") + "</div>"; }).join("") : empty(ND);
    if (age > 7) $("top").innerHTML = "<div class='tip' style='margin:0 0 8px'><b>These numbers are " + age + " days old.</b> Pull fresh Instagram numbers before you judge.</div>" + $("top").innerHTML;
  }
  function drawAgentsPage() {
    var sp = g("factory", "spend"), A = g("agents", "stages") || [], sum = function (k) { return A.reduce(function (a, x) { return a + (x[k] || 0); }, 0); };
    var last = A.reduce(function (a, x) { return !a || (x.last_at && x.last_at > a) ? x.last_at : a; }, null);
    $("amets").innerHTML = met("cpu", "Jobs today", g("agents", "stages") ? sum("today") : ND, "", true) + met("plan", "Jobs this week", g("agents", "stages") ? sum("week") : ND, "") +
      met("down", "Failed this week", g("agents", "stages") ? sum("failed_week") : ND, sum("failed_week") ? dl("check the log", "down") : dl("none")) +
      met("clock", "AI spend this month", sp ? "$" + sp.month_usd.toFixed(2) : ND, "", true, sp ? "$" + sp.week_usd.toFixed(2) + " in the last 7 days · " + sp.stopped_month + " jobs stopped by a limit" : "no AI job log yet");
    $("agents").innerHTML = agentsList(g("agents", "stages"));
    var K = sp ? Object.keys(sp.by_kind) : [], km = Math.max.apply(null, K.map(function (k) { return sp.by_kind[k]; }).concat([0.01]));
    $("spend").innerHTML = K.length ? K.map(function (k) { return "<div class='r' data-s><span>" + esc(k) + "</span><div class='pbar'><i style='width:" + Math.round(sp.by_kind[k] / km * 100) + "%'></i></div><span class='n'><strong>$" + sp.by_kind[k].toFixed(2) + "</strong></span></div>"; }).join("") +
      "<div class='tip'><b>" + (last ? "Last job " + since(last) + "." : "") + "</b> Amounts from the AI job log; monthly limits are on Brand and limits.</div>" : empty(sp ? "No paid jobs this month." : ND);
  }
  function drawBrand() {
    var miss = g("foundation", "missing") || [];
    $("fsub").textContent = nv(g("foundation", "files_present")) + " of " + nv(g("foundation", "files_expected")) + " files in place";
    $("found").innerHTML = "<dt>Last updated</dt><dd>" + dfmt(g("foundation", "last_updated")) + "</dd><dt>Missing</dt><dd>" + (miss.length ? esc(miss.join(", ")) : "none") + "</dd>";
    var used = g("caps", "jobs_used"), max = g("caps", "max_jobs") || {}, ks = Object.keys(max);
    $("caps").innerHTML = ks.length ? ks.map(function (k) {
      var u = used && used[k] !== undefined ? used[k] : null, pc = u === null || !max[k] ? 0 : Math.min(100, Math.round(u / max[k] * 100));
      return "<div class='r' data-s><span>" + esc(JOB[k] || k) + "</span><div class='pbar'><i class='" + (u !== null && u >= max[k] ? "full" : "") + "' style='width:" + pc + "%'></i></div><span class='n " + (u === null ? "nd" : "") + "'>" + (u === null ? ND : "<strong>" + u + "</strong> of " + max[k]) + "</span></div>";
    }).join("") : empty(ND);
    var ho = g("health", "overall"), hp = g("health", "problems") || [];
    $("hsub").textContent = ho ? "Checked " + dfmt(g("health", "checked")) : "The health check has not run";
    $("health").innerHTML = ho ? "<p>" + bd(ho.toUpperCase(), ho === "green" ? "ok" : ho === "red" ? "bad" : "warn") + " " + nv(g("health", "green_count")) + " checks passing</p>" + hp.map(function (p) { return "<div class='li'><div class='t'><b>" + esc(p.area) + "</b><small>" + esc(p.message) + (p.fix ? " Fix: " + esc(p.fix) : "") + "</small></div>" + bd(p.level, p.level === "red" ? "bad" : "warn") + "</div>"; }).join("") : empty(ND);
    var modes = g("approvals", "modes") || {};
    $("modes").innerHTML = [["Render", modes.render], ["Publish", modes.publish], ["Brand changes", modes.brand_changes]].map(function (x) { return "<dt>" + x[0] + "</dt><dd>" + esc(nv(x[1])) + "</dd>"; }).join("");
  }
  function drawGallery() {
    var G = window.__GALLERY || [];
    $("gcount").textContent = G.length ? G.length + " item" + (G.length > 1 ? "s" : "") + " in this month's plan" : "No creatives yet";
    $("gallery").innerHTML = G.map(function (p) {
      return "<div class='card gcard' data-s>" + (p.thumb ? "<img alt='' src='" + p.thumb + "'>" : "<div class='ph0'>no preview</div>") +
        "<div class='gb'><small class='mut'>" + esc(p.format) + (p.date ? " · " + esc(dfmt(p.date)) : "") + "</small><b>" + esc(p.title || p.format) + "</b>" +
        (p.status ? bd(p.status, p.status === "Waiting for your OK" ? "warn" : p.status === "Made" ? "ok" : "") : "") +
        (p.caption ? "<details><summary>Caption</summary><p>" + esc(p.caption) + "</p></details>" : "") + "</div></div>";
    }).join("");
  }
  function drawSummary() {
    var L = window.__SUMMARY || [];
    $("summary").hidden = !L.length;
    $("summary").innerHTML = L.length ? "<b>Since yesterday:</b> " + L.map(esc).join(" · ") : "";
  }

  // ---------------------------------------------------------------- 3D record card (office page)
  function drawNeeds() {
    var w = waitN(), bl = g("approvals", "blocked");
    var txt = w === null ? "Approval status: " + ND + "." : (w ? w + " item" + (w > 1 ? "s" : "") + " waiting for your approval. " : "Nothing waiting for approval. ");
    txt += bl === null ? "" : (bl ? "Something is blocked." : "Nothing blocked.");
    document.querySelectorAll(".tick").forEach(function (e) { e.textContent = txt; });
    var Q = g("work", "queue") || []; $("nq").hidden = !Q.length; $("nq").textContent = Q.length;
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
  function push() {
    if (!world) return;
    var st = g("production", "stages_by_format") || {}, used = g("caps", "jobs_used") || {}, max = g("caps", "max_jobs") || {};
    FM.forEach(function (f) { var s = st[f[0]] || {}, done = ST.filter(function (x) { return s[x[0]]; }).length; world.setStatus(f[2], done === 4 ? "free" : "busy"); });
    ["t2i", "i2i", "i2v"].forEach(function (k) { world.setGauge(k, used[k] !== undefined && max[k] ? used[k] / max[k] : 0, used[k] !== undefined && used[k] >= max[k]); });
    world.setCount("inbox", waitN() || 0);
  }
  function ago() {
    if (!D || !D.synced_at) { $("upd").textContent = "no sync yet"; return; }
    $("upd").textContent = "· synced " + since(D.synced_at);
    $("live").classList.toggle("paused", !!g("factory", "paused")); $("live").title = g("factory", "paused") ? "The factory is paused" : "Running";
    var when = new Date(D.synced_at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    $("datanote").innerHTML = D.mode === "sample"
      ? "<span><b>Sample data.</b> These numbers are made up to show the look. Nothing here is from the client's files.</span>"
      : "<span><b>Real data from the client folder</b>, read " + when + ". Every number comes from a file; a missing source says \"no data\".</span>";
  }

  // ---------------------------------------------------------------- draw everything, pages, controls
  function apply(d) {
    if (d) D = d; R = build();
    drawMets(); chart("chart"); drawTarget();
    $("dqueue").innerHTML = queueTable(g("work", "queue"), 5);
    $("dcal").innerHTML = calList(4) + bestTip();
    $("dposts").innerHTML = postsTable(g("work", "posts"), 5, false);
    $("posts").innerHTML = postsTable(g("work", "posts"), 0, true);
    var L = g("plan", "schedule") || [], up = L.filter(function (p) { return p.date >= today(); }).length;
    $("calmonth").textContent = nv(g("plan", "month")); $("cal").innerHTML = calList(0); $("calsub").textContent = up + " coming up";
    $("best").innerHTML = bestTip();
    drawFloor(); drawActivity(); drawTrends(); drawLearn(); drawWaits(); drawChecks(); drawColours();
    drawResults(); drawAgentsPage(); drawBrand(); drawNeeds(); ago(); push();
    if (!R[cur]) cur = "counter"; drawPanel(); filter();
  }
  var tried = false;
  function openWorld() {
    if (tried) return; tried = true;
    try { world = window.createWorld($("world"), show, { logo: "LOGO_BIG" }); } catch (e) { $("world").textContent = "3D needs WebGL."; }
    if (world) { push(); world.select("counter", false); }
  }
  var PAGES = ["dashboard", "approvals", "posts", "quality", "calendar", "results", "trends", "agents", "creatives", "brand", "office"];
  function go() {
    var p = (location.hash || "#dashboard").slice(1); if (p === "3d") p = "office"; if (PAGES.indexOf(p) < 0) p = "dashboard";
    document.querySelectorAll("[data-p]").forEach(function (s) { s.hidden = s.dataset.p !== p; });
    document.querySelectorAll(".mi").forEach(function (a) { a.classList.toggle("on", a.dataset.page === p); if (a.dataset.page === p) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    document.body.classList.remove("open"); $("scrim").hidden = true;
    var on = document.querySelector(".mi[data-page='" + p + "'] span"); $("crumb").textContent = on ? on.textContent : "Dashboard";
    if (p === "office") openWorld();
    filter(); window.scrollTo(0, 0);
  }
  window.addEventListener("hashchange", go);
  // shoot.py and old links click [data-view=office]; make that a plain page change
  document.querySelectorAll("[data-view]").forEach(function (a) { a.addEventListener("click", function (e) { e.preventDefault(); location.hash = "office"; go(); }); });
  function filter() {
    var q = $("q").value.trim().toLowerCase();
    document.querySelectorAll("section:not([hidden]) [data-s]").forEach(function (r) { r.hidden = !!q && r.textContent.toLowerCase().indexOf(q) < 0; });
  }
  $("q").addEventListener("input", filter);
  $("tog").onclick = function () { if (window.innerWidth < 1024) { var o = document.body.classList.toggle("open"); $("scrim").hidden = !o; } else document.body.classList.toggle("mini"); };
  $("scrim").onclick = function () { document.body.classList.remove("open"); this.hidden = true; };
  function themeBtn() { var d = document.documentElement.dataset.theme === "dark"; $("theme").innerHTML = ic(d ? "sun" : "moon"); $("theme").title = d ? "Light look" : "Dark look"; }
  $("theme").onclick = function () { var t = document.documentElement.dataset.theme === "dark" ? "light" : "dark"; document.documentElement.dataset.theme = t; try { localStorage.setItem("dash-theme", t); } catch (e) { } themeBtn(); };
  themeBtn();

  R = build();
  ["counter", "plan", "desk-reel", "desk-carousel", "desk-poster", "desk-story", "gauge", "library", "plane", "globe", "sofa", "health"].forEach(function (id) {
    var b = document.createElement("button"); b.type = "button"; b.dataset.id = id; b.textContent = R[id].tag; b.setAttribute("aria-pressed", "false");
    var wid = { plan: "map", library: "rack" }[id] || id;
    /* health has no 3D object */ b.onclick = function () { world && id !== "health" ? world.select(wid) : show(id); }; $("chips").appendChild(b);
  });
  $("ini").textContent = (document.title.replace(/ Dashboard$/, "").match(/\b\w/g) || ["?"]).slice(0, 2).join("");
  cur = "counter"; drawGallery(); drawSummary(); apply(null); go();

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
