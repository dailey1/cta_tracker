// Chicago 'L' live map: draws core's snapshot onto the inlined SVG.
// The server does all parsing and placement; this file only draws.
// CTA text is always inserted with textContent (never innerHTML).
"use strict";

(() => {
  const POLL_MS = 30_000;
  const RETRY_MS = 30_000;
  const R_STATION = 3.7; // full-size dot radius (map units)
  const GLIDE_MS = 1600; // matches `.train` transform transition in app.css
  // Comet tail behind a moving dot: length along its lane path (map units,
  // so it scales with zoom like the track), capped to the track behind it.
  const TAIL_LEN = R_STATION * 4.2;
  const TAIL_SAMPLES = 10;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const SVGNS = "http://www.w3.org/2000/svg";

  const svg = document.getElementById("cta-map");
  const trainsLayer = document.getElementById("trains");
  const statusLayer = document.getElementById("status");
  const popup = document.getElementById("popup");
  const overlay = document.getElementById("overlay");
  const overlaySub = document.getElementById("overlay-sub");
  const banner = document.getElementById("banner");
  const note = document.getElementById("note");
  const updated = document.getElementById("updated");
  const resetBtn = document.getElementById("reset");

  const LINE_NAMES = { Red: "Red", Blue: "Blue", Brn: "Brown", G: "Green", Org: "Orange", P: "Purple", Pink: "Pink", Y: "Yellow" };
  const lineColor = (id) => {
    const g = document.getElementById(`line-${id}`);
    return (g && g.getAttribute("stroke")) || "#888";
  };

  // ------------------------------------------------------------ helpers
  function el(tag, attrs = {}, kids = []) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "text") e.textContent = v;
      else if (k === "style") Object.assign(e.style, v);
      else e.setAttribute(k, v);
    }
    for (const k of kids) if (k) e.append(k);
    return e;
  }
  function sv(tag, attrs = {}) {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    return e;
  }
  /** "2026-12-21T14:05:09" -> "14:05:09" (already Central time; no conversion). */
  const hms = (ts) => (ts || "").slice(11, 19);
  const hm = (ts) => (ts || "").slice(11, 16);

  // ------------------------------------------------------------ trains
  const trains = new Map(); // key -> { g, body, dot, nose, ring, halo, tail, grad }
  const pathCache = new Map();
  // Tails sit in their own layer under every dot, so a tail never hides a dot.
  const tailsLayer = sv("g", { id: "tails", "aria-hidden": "true" });
  const tailDefs = sv("defs");
  tailsLayer.append(tailDefs);
  trainsLayer.prepend(tailsLayer);

  /** Stable 0..1 pulse phase from the run number, so trains don't pulse in lockstep. */
  function phaseOf(run) {
    let h = 2166136261;
    for (const c of String(run)) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    return ((h >>> 0) % 1000) / 1000;
  }

  /** Point and unit direction of travel at distance `s` along a lane path. */
  function pointDir(lp, s) {
    const p = lp.p.getPointAtLength(s);
    const a = lp.p.getPointAtLength(Math.max(0, s - 0.6));
    const b = lp.p.getPointAtLength(Math.min(lp.len, s + 0.6));
    const dx = b.x - a.x, dy = b.y - a.y, n = Math.hypot(dx, dy) || 1;
    return { x: p.x, y: p.y, ux: dx / n, uy: dy / n };
  }

  /** Tapered comet tail from distance `s` back along the lane path (toward
   * where the train came from). Returns null when there's too little track. */
  function tailGeometry(lp, s, r) {
    const L = Math.min(TAIL_LEN, s);
    if (L < r * 1.2) return null;
    const left = [], right = [];
    for (let i = 0; i <= TAIL_SAMPLES; i++) {
      const u = i / TAIL_SAMPLES; // 0 = tip of the tail, 1 = under the dot
      const q = pointDir(lp, s - L + u * L);
      const w = 0.15 + r * 0.8 * Math.pow(u, 0.9);
      left.push(`${(q.x - q.uy * w).toFixed(2)} ${(q.y + q.ux * w).toFixed(2)}`);
      right.push(`${(q.x + q.uy * w).toFixed(2)} ${(q.y - q.ux * w).toFixed(2)}`);
    }
    const tip = lp.p.getPointAtLength(s - L), head = lp.p.getPointAtLength(s);
    return { d: `M${left.join("L")}L${right.reverse().join("L")}Z`, tip, head };
  }

  function lanePath(segment, lane) {
    const id = `seg-${segment}-${lane}`;
    if (!pathCache.has(id)) {
      const p = document.getElementById(id);
      pathCache.set(id, p ? { p, len: p.getTotalLength() } : null);
    }
    return pathCache.get(id);
  }

  function makeTrain(key, t) {
    const color = lineColor(t.line);
    const g = sv("g", { class: "train entering", "data-key": key, tabindex: "-1" });
    const halo = sv("circle", { class: "halo", r: R_STATION * 2.1, fill: color });
    const hit = sv("circle", { class: "hit", r: 7 });
    const ring = sv("circle", { class: "ring", r: R_STATION + 2.2, stroke: color });
    // The body (dot + nose) is what pulses.
    const body = sv("g", { class: "body" });
    const nose = sv("path", { class: "nose", fill: color });
    const dot = sv("circle", { class: "dot", r: R_STATION, fill: color });
    body.append(nose, dot);
    g.append(halo, hit, ring, body);
    trainsLayer.append(g);
    const gid = `tg-${key.replace(/[^A-Za-z0-9_-]/g, "_")}`;
    const grad = sv("linearGradient", { id: gid, gradientUnits: "userSpaceOnUse" });
    grad.append(
      sv("stop", { offset: "0", "stop-color": color, "stop-opacity": "0" }),
      sv("stop", { offset: "1", "stop-color": color, "stop-opacity": "0.6" }),
    );
    tailDefs.append(grad);
    const tail = sv("path", { class: "tail hidden", fill: `url(#${gid})` });
    tailsLayer.append(tail);
    const rec = { g, body, dot, nose, ring, halo, tail, grad, tailKey: undefined, tailTimer: 0, data: t };
    g.addEventListener("pointerenter", () => hoverShow(() => trainPopup(rec.data), g));
    g.addEventListener("pointerleave", hoverHide);
    g.addEventListener("click", (ev) => { ev.stopPropagation(); pin(() => trainPopup(rec.data), g); });
    requestAnimationFrame(() => requestAnimationFrame(() => g.classList.remove("entering")));
    return rec;
  }

  function placeTrain(rec, t, first) {
    rec.data = t;
    const lp = lanePath(t.segment, t.lane);
    if (!lp) return false;
    const s = Math.max(0, Math.min(1, t.t)) * lp.len;
    const pt = pointDir(lp, s);
    if (first) rec.g.style.transition = "none";
    rec.g.style.transform = `translate(${pt.x}px, ${pt.y}px)`;
    if (first) { void rec.g.getBoundingClientRect(); rec.g.style.transition = ""; }
    const moving = !t.at_station;
    rec.g.classList.toggle("moving", moving);
    const r = R_STATION * t.style.scale;
    rec.dot.setAttribute("r", r.toFixed(2));
    // Stopped: a small nose on the side it will leave from (direction of travel).
    const deg = (Math.atan2(pt.uy, pt.ux) * 180) / Math.PI;
    rec.nose.setAttribute("d", `M${(r * 0.4).toFixed(2)} ${(-r * 0.78).toFixed(2)}L${(r + 2.8).toFixed(2)} 0L${(r * 0.4).toFixed(2)} ${(r * 0.78).toFixed(2)}Z`);
    rec.nose.setAttribute("transform", `rotate(${deg.toFixed(1)})`);
    // Pulse: fixed period from core; phase staggered per run.
    const period = t.style.flash_ms || 3000;
    rec.body.style.setProperty("--flash", `${period}ms`);
    rec.body.style.setProperty("--phase", `${-Math.round(phaseOf(t.run) * period)}ms`);
    rec.ring.style.display = t.style.ring ? "" : "none";
    updateTail(rec, lp, s, r, moving, first);
    return true;
  }

  /** Redraw the comet tail when the train's drawn position changes. The dot
   * glides there over GLIDE_MS, so the old tail fades out, and the new one is
   * drawn at the destination and fades in once the dot has arrived. */
  function updateTail(rec, lp, s, r, moving, first) {
    const key = moving ? `${lp.p.id}@${s.toFixed(1)}` : null;
    if (key === rec.tailKey) return;
    rec.tailKey = key;
    clearTimeout(rec.tailTimer);
    const draw = () => {
      const geo = moving ? tailGeometry(lp, s, r) : null;
      if (!geo) { rec.tail.classList.add("hidden"); return; }
      rec.tail.setAttribute("d", geo.d);
      for (const [k, v] of [["x1", geo.tip.x], ["y1", geo.tip.y], ["x2", geo.head.x], ["y2", geo.head.y]]) rec.grad.setAttribute(k, v.toFixed(2));
      requestAnimationFrame(() => requestAnimationFrame(() => rec.tail.classList.remove("hidden")));
    };
    if (first || reducedMotion.matches) { draw(); return; }
    rec.tail.classList.add("hidden");
    rec.tailTimer = setTimeout(draw, GLIDE_MS);
  }

  function renderTrains(list) {
    const seen = new Set();
    for (const t of list) {
      const key = `${t.line}-${t.run}`;
      seen.add(key);
      let rec = trains.get(key);
      const first = !rec;
      if (!rec) { rec = makeTrain(key, t); trains.set(key, rec); }
      if (!placeTrain(rec, t, first)) { dropTrain(key, rec, false); continue; }
      // A popup open on this train shows the new data.
      if (popupAnchor === rec.g && pinned) refreshPopup(() => trainPopup(rec.data), rec.g);
    }
    for (const [key, rec] of trains) {
      if (!seen.has(key)) dropTrain(key, rec, true);
    }
  }

  function dropTrain(key, rec, fade) {
    trains.delete(key);
    clearTimeout(rec.tailTimer);
    // pointerleave never fires for a removed element, so close its popup here.
    if (popupAnchor === rec.g) hidePopup();
    const remove = () => { rec.g.remove(); rec.tail.remove(); rec.grad.remove(); };
    if (fade) {
      rec.g.classList.add("leaving");
      rec.tail.classList.add("hidden");
      setTimeout(remove, 900);
    } else {
      remove();
    }
  }

  // ------------------------------------------------------------ popups
  let pinned = null; // { anchor }
  let popupAnchor = null; // element the visible popup belongs to
  let hoverTimer = null;
  let popupToken = 0;

  function positionPopup(anchor) {
    const r = anchor.getBoundingClientRect();
    const pw = popup.offsetWidth, ph = popup.offsetHeight;
    let x = r.right + 12, y = r.top - 8;
    if (x + pw > innerWidth - 8) x = r.left - pw - 12;
    if (x < 8) x = 8;
    if (y + ph > innerHeight - 8) y = innerHeight - ph - 8;
    if (y < 8) y = 8;
    popup.style.left = `${x}px`;
    popup.style.top = `${y}px`;
  }

  function showPopup(build, anchor) {
    popupAnchor = anchor;
    const token = ++popupToken;
    popup.replaceChildren(...build((nodes) => {
      if (token !== popupToken) return; // a newer popup replaced this one
      popup.replaceChildren(...nodes);
      positionPopup(anchor);
    }));
    popup.hidden = false;
    positionPopup(anchor);
    requestAnimationFrame(() => popup.classList.add("shown"));
  }

  /** Replace the contents of the visible popup in place (no fade). */
  function refreshPopup(build, anchor) {
    const token = ++popupToken;
    popup.replaceChildren(...build((nodes) => {
      if (token !== popupToken) return;
      popup.replaceChildren(...nodes);
      positionPopup(anchor);
    }));
    positionPopup(anchor);
  }

  function hidePopup() {
    popupToken++;
    popup.classList.remove("shown", "pinned");
    popup.hidden = true;
    document.querySelectorAll(".station.active, .lbl.active").forEach((e) => e.classList.remove("active"));
    pinned = null;
    popupAnchor = null;
  }

  // Station popups wait a little longer: each one asks the CTA for arrivals,
  // so sweeping the pointer across the Loop shouldn't fire a dozen requests.
  const HOVER_MS = 60, STATION_HOVER_MS = 250;
  function hoverShow(build, anchor, delay = HOVER_MS) {
    if (pinned) return;
    clearTimeout(hoverTimer);
    hoverTimer = setTimeout(() => showPopup(build, anchor), delay);
  }
  function hoverHide() {
    clearTimeout(hoverTimer);
    if (!pinned) hidePopup();
  }
  function pin(build, anchor) {
    clearTimeout(hoverTimer);
    hidePopup();
    showPopup(build, anchor);
    popup.classList.add("pinned");
    pinned = { anchor };
  }

  function zoneNote(zone) {
    return el("div", { class: "foot", text: `All times ${zone || "Central"}` });
  }

  function trainPopup(t) {
    const color = lineColor(t.line);
    const nodes = [
      el("h2", { text: `${LINE_NAMES[t.line] || t.line} Line` }),
      el("div", { class: "sub", text: `Run ${t.run} · to ${t.destination}` }),
      el("ul", {}, [
        el("li", {}, [
          el("span", { class: "dot", style: { background: color } }),
          el("span", { class: "dest", text: t.at_station ? `At ${stationName(t.at_station) || t.next_station}` : `Next: ${t.next_station}` }),
          t.approaching && !t.at_station ? el("span", { class: "when", text: "Approaching" }) : null,
        ]),
      ]),
    ];
    if (t.delayed) nodes.push(el("span", { class: "flag", text: "Delayed" }));
    return nodes;
  }

  function stationName(id) {
    const g = document.getElementById(`st-${id}`);
    return g ? g.dataset.name : "";
  }

  function stationPopup(id) {
    return (update) => {
      const g = document.getElementById(`st-${id}`);
      const name = g ? g.dataset.name : "Station";
      const lines = g ? g.dataset.lines.split(" ") : [];
      const head = [
        el("h2", { text: name }),
        el("div", { class: "chips" }, lines.map((l) => el("span", { class: "chip", title: `${LINE_NAMES[l] || l} Line`, style: { background: lineColor(l) } }))),
      ];
      const notes = stationNotes(id);
      fetch(`/api/arrivals/${id}`, { cache: "no-store" })
        .then((r) => r.json().then((j) => ({ ok: r.ok, busy: r.status === 429, j })))
        .then(({ ok, busy, j }) => {
          if (busy) throw new Error("busy");
          if (!ok) throw new Error("unavailable");
          const items = j.next.length
            ? j.next.map((a) => el("li", {}, [
                el("span", { class: "dot", style: { background: lineColor(a.line) } }),
                el("span", { class: "dest", text: a.destination }),
                el("span", { class: "when", text: a.minutes <= 0 ? `Due · ${a.time}` : `${a.minutes} min · ${a.time}` }),
              ]))
            : [el("li", { class: "muted", text: "No upcoming trains" })];
          const flags = j.next.some((a) => a.delayed) ? [el("span", { class: "flag", text: "Delays reported" })] : [];
          update([...head, el("ul", {}, items), ...flags, ...notes, zoneNote(j.zone)]);
        })
        .catch((e) => update([...head, el("div", { class: "muted", text: e && e.message === "busy" ? "Busy, try again in a moment" : "Arrival times unavailable" }), ...notes]));
      return [...head, el("div", { class: "muted", text: "Loading arrivals…" }), ...notes];
    };
  }

  // Station notices from the latest snapshot (filled by renderStatus).
  let stationAlerts = new Map(); // mapid -> [{ headline, closed }]
  function stationNotes(id) {
    const list = stationAlerts.get(Number(id)) || [];
    return list.map((a) => el("div", { class: "alert" }, [
      a.closed ? el("span", { class: "flag bad", text: "Closed" }) : null,
      el("div", { text: a.headline }),
    ]));
  }

  function wireStations() {
    document.querySelectorAll("#stations .station").forEach((g) => {
      const id = g.id.slice(3);
      const label = document.getElementById(`lbl-${id}`);
      const anchor = g;
      const activate = (on) => { g.classList.toggle("active", on); if (label) label.classList.toggle("active", on); };
      for (const target of [g, label]) {
        if (!target) continue;
        target.addEventListener("pointerenter", () => { if (!pinned) activate(true); hoverShow(stationPopup(id), anchor, STATION_HOVER_MS); });
        target.addEventListener("pointerleave", () => { if (!pinned) activate(false); hoverHide(); });
        target.addEventListener("click", (ev) => { ev.stopPropagation(); pin(stationPopup(id), anchor); activate(true); });
      }
    });
    document.addEventListener("click", (ev) => { if (pinned && !popup.contains(ev.target)) hidePopup(); });
    document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") hidePopup(); });
  }

  // ------------------------------------------------------------ status (alerts)
  function renderStatus(status) {
    statusLayer.replaceChildren();
    document.querySelectorAll("#stations .station.closed").forEach((g) => {
      g.classList.remove("closed");
      g.querySelectorAll(".xmark").forEach((x) => x.remove());
    });
    stationAlerts = new Map();
    const lines = [];
    if (!status) { setBanner(null); return; }
    for (const s of status.segments || []) {
      const c = document.getElementById(`segc-${s.segment}`);
      if (!c) continue;
      const d = c.getAttribute("d");
      if (s.state === "no_service") {
        statusLayer.append(sv("path", { d, class: "seg-none", fill: "none", stroke: "url(#hatch)", "stroke-width": 9, "stroke-linecap": "round" }));
      } else {
        statusLayer.append(sv("path", { d, class: "seg-partial", fill: "none", stroke: "#F6F4EF", "stroke-width": 8, "stroke-dasharray": "5 4" }));
      }
    }
    for (const st of status.stations || []) {
      const list = stationAlerts.get(st.station) || [];
      list.push({ headline: st.headline, closed: st.state === "closed" });
      stationAlerts.set(st.station, list);
      if (st.state !== "closed") continue;
      const g = document.getElementById(`st-${st.station}`);
      if (!g || g.classList.contains("closed")) continue;
      // Hollow, dashed marker with a small ✕ (works for circles and capsules).
      g.classList.add("closed");
      const b = g.getBBox();
      const cx = b.x + b.width / 2, cy = b.y + b.height / 2, k = 2.1;
      g.append(sv("path", { class: "xmark", d: `M${cx - k} ${cy - k}L${cx + k} ${cy + k}M${cx + k} ${cy - k}L${cx - k} ${cy + k}` }));
    }
    for (const n of status.banners || []) lines.push(n);
    setBanner(lines.length ? lines : null);
  }

  // ------------------------------------------------------------ banner, notes, states
  let serverDownSince = null;
  let lastTimestamp = null;
  let lastZone = "";
  let statusBanner = null;

  function setBanner(lines) {
    statusBanner = lines;
    drawBanner();
  }
  function drawBanner() {
    const rows = [];
    if (document.body.classList.contains("server-down")) {
      const since = lastTimestamp ? ` — showing data from ${hm(lastTimestamp)} ${lastZone}` : "";
      rows.push(el("p", { text: `Can't reach the local server${since}. Retrying…` }));
    }
    for (const b of statusBanner || []) {
      rows.push(el("p", {}, [el("span", { class: "swatch", style: { background: lineColor(b.line) } }), document.createTextNode(b.text)]));
    }
    banner.replaceChildren(...rows);
    banner.hidden = rows.length === 0;
  }

  function setState(state) {
    document.body.classList.toggle("cta-down", state === "cta-down");
    document.body.classList.toggle("server-down", state === "server-down");
    overlay.hidden = state !== "cta-down";
    if (state === "cta-down") hidePopup();
    drawBanner();
  }

  // ------------------------------------------------------------ polling
  let timer = null;
  let inFlight = false;

  async function poll() {
    clearTimeout(timer);
    timer = null;
    if (inFlight) return; // the running poll reschedules itself when done
    inFlight = true;
    let next = POLL_MS;
    try {
      const r = await fetch("/api/snapshot", { cache: "no-store" });
      let j = null;
      try { j = await r.json(); } catch (_) { /* non-JSON */ }
      if (r.ok && j) {
        renderTrains(j.trains);
        renderStatus(j.status);
        lastTimestamp = j.timestamp;
        lastZone = j.zone;
        updated.textContent = `Last updated ${hms(j.timestamp)} ${j.zone}`;
        note.hidden = j.latency !== "slow";
        note.textContent = "CTA responding slowly";
        document.body.classList.remove("stale");
        serverDownSince = null;
        setState("ok");
      } else {
        // The local server answered, but the CTA didn't (503) or something else broke.
        const hint = j && j.error && j.error.kind === "cta"
          ? (j.error.code === 101 ? "The CTA didn't accept the API key. Check api.key (see howto.md)."
            : j.error.code === 102 ? "Today's CTA request limit has been reached." : "")
          : "";
        const last = j && j.last_ok ? `Last good data: ${hm(j.last_ok)} ${lastZone || ""}`.trim() : "";
        overlaySub.textContent = [hint, last].filter(Boolean).join(" · ");
        note.hidden = true;
        setState("cta-down");
        next = RETRY_MS;
      }
    } catch (_) {
      // fetch() itself failed: the local server is unreachable.
      serverDownSince = serverDownSince || Date.now();
      document.body.classList.add("stale");
      setState("server-down");
      next = RETRY_MS;
    }
    inFlight = false;
    clearTimeout(timer);
    timer = document.visibilityState === "visible" ? setTimeout(poll, next) : null;
  }

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") poll();
    else clearTimeout(timer);
  });

  // ------------------------------------------------------------ zoom & pan
  const vb0 = svg.viewBox.baseVal;
  const home = { x: vb0.x, y: vb0.y, w: vb0.width, h: vb0.height };
  let view = { ...home };

  function applyView() {
    svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`);
    resetBtn.hidden = Math.abs(view.w - home.w) < 1 && Math.abs(view.x - home.x) < 1 && Math.abs(view.y - home.y) < 1;
    if (pinned) positionPopup(pinned.anchor);
  }
  function clampView() {
    view.w = Math.min(home.w, Math.max(home.w / 10, view.w));
    view.h = view.w * (home.h / home.w);
    const mx = home.w * 0.25, my = home.h * 0.25;
    view.x = Math.min(home.x + home.w - view.w + mx, Math.max(home.x - mx, view.x));
    view.y = Math.min(home.y + home.h - view.h + my, Math.max(home.y - my, view.y));
  }
  function toMap(clientX, clientY) {
    const p = new DOMPoint(clientX, clientY).matrixTransform(svg.getScreenCTM().inverse());
    return { x: p.x, y: p.y };
  }
  svg.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    const before = toMap(ev.clientX, ev.clientY);
    const k = Math.exp(ev.deltaY * 0.0015);
    view.w *= k; view.h *= k;
    clampView();
    svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`);
    const after = toMap(ev.clientX, ev.clientY);
    view.x += before.x - after.x; view.y += before.y - after.y;
    clampView();
    applyView();
  }, { passive: false });

  let drag = null;
  svg.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    drag = { x: ev.clientX, y: ev.clientY, moved: false, start: { ...view } };
  });
  window.addEventListener("pointermove", (ev) => {
    if (!drag) return;
    const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 4) return;
    if (!drag.moved) { drag.moved = true; svg.classList.add("dragging"); svg.setPointerCapture?.(ev.pointerId); }
    const ctm = svg.getScreenCTM();
    view.x = drag.start.x - dx / ctm.a;
    view.y = drag.start.y - dy / ctm.d;
    clampView();
    applyView();
  });
  window.addEventListener("pointerup", (ev) => {
    if (drag && drag.moved) {
      svg.classList.remove("dragging");
      // swallow the click that ends a drag
      const stop = (e) => { e.stopPropagation(); window.removeEventListener("click", stop, true); };
      window.addEventListener("click", stop, true);
      setTimeout(() => window.removeEventListener("click", stop, true), 0);
    }
    drag = null;
    void ev;
  });
  svg.addEventListener("dblclick", () => { view = { ...home }; applyView(); });
  resetBtn.addEventListener("click", (ev) => { ev.stopPropagation(); view = { ...home }; applyView(); });
  window.addEventListener("resize", () => { if (pinned) positionPopup(pinned.anchor); });

  // ------------------------------------------------------------ go
  wireStations();
  poll();
})();
