"""The tier board: drag games between tiers by mouse, touch or keyboard.

A components-v2 component drawn in the page (no iframe, like copy_button.py),
in plain JS with no build step. Why not streamlit-sortables: it sorts plain
strings (no covers) and has no tap-to-move.

How to move a card:
* Mouse or pen: drag it.  Touch: press and hold (a quarter second), then drag.
* Tap or click a card to select it (its details show above the board), then tap
  the tier to move it to; tap it again to deselect.
* Keyboard: Tab to a card, Space or Enter picks it up, the arrow keys move it
  (Up / Down: tier, Left / Right: position), Space or Enter drops it, Escape puts
  it back. Every move is announced in an aria-live region.
* Ctrl+Z / Ctrl+Shift+Z (or the buttons) undo and redo, inside the browser.
* The × on a card (or Delete) takes a game off the list (``removed``); Reset or
  Put them back returns it to Not ranked.

Python ↔ board:
* Python passes ``board`` (see tierlist.py), ``games`` (id → name, cover, plays…),
  ``rev`` and ``storage_key``. A new ``rev`` makes the board load ``board``;
  with the same ``rev`` the board keeps what the user did.
* Every change is saved to localStorage (``bggtools.tier.<storage_key>``) at
  once and sent back as state ``board`` (with its ``rev``) after a short pause.
* ``restore=True``: on mount, a board saved in this browser is sent back as
  state ``restored`` with its ``key`` (Python merges it with the source's games
  and bumps rev).
Styles: CSS below, light-dark() pairs as in DESIGN.md (Tier Board).
"""
from __future__ import annotations

import streamlit as st

_HTML = """<div class="tb-root"></div>"""

_CSS = """
.tb-root { --tb-ink: light-dark(#20242c, #e9ecf1); --tb-pencil: light-dark(#4a5262, #aab3c2);
  --tb-pen: light-dark(#2f5d8a, #7fa8d6); --tb-lane: light-dark(#e9eef4, #1f232b);
  --tb-rule: light-dark(#20242c, #6b7587); --tb-hair: light-dark(#c9d0da, #343a45);
  --tb-empty: light-dark(#d3d9e1, #3a414e); --tb-paper: light-dark(#ffffff, #16191f);
  --tb-red: light-dark(#c2372f, #ef6b5e);
  color: var(--tb-ink); font-size: 1rem; }
.tb-tools { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin: 0 0 .6rem; }
.tb-btn { font: inherit; font-weight: 600; min-height: 2.5rem; padding: .3rem .9rem; border-radius: 4px;
  border: 1px solid var(--tb-pen); background: transparent; color: var(--tb-pen); cursor: pointer; }
.tb-btn:hover:not(:disabled) { background: color-mix(in srgb, var(--tb-pen) 12%, transparent); }
.tb-btn:disabled { border-color: var(--tb-hair); color: var(--tb-pencil); cursor: default; }
.tb-btn:focus-visible, .tb-card:focus-visible, .tb-label:focus-visible, .tb-lane:focus-visible {
  outline: 2px solid var(--tb-pen); outline-offset: 2px; }
.tb-hint { color: var(--tb-pencil); }
.tb-detail { min-height: 2.6rem; border: 1px solid var(--tb-hair); border-radius: 6px; background: var(--tb-lane);
  padding: .45rem .9rem; margin: 0 0 .6rem; line-height: 1.5; }
.tb-detail b { font-weight: 700; }
.tb-detail a { color: var(--tb-pen); font-weight: 600; }
.tb-board { border: 2px solid var(--tb-rule); border-radius: 4px; overflow: hidden; }
.tb-row { display: grid; grid-template-columns: 6.5rem 1fr; border-top: 2px solid var(--tb-rule); }
.tb-row:first-child { border-top: 0; }
.tb-label { display: flex; align-items: center; justify-content: center; text-align: center; padding: .4rem;
  font-weight: 700; font-size: 1.15rem; line-height: 1.2; word-break: break-word; border: 0;
  border-right: 2px solid var(--tb-rule); cursor: pointer; font-family: inherit; }
.tb-readonly .tb-label { cursor: default; }
.tb-lane { display: flex; flex-wrap: wrap; gap: .4rem; padding: .4rem; min-height: 7.6rem;
  background: var(--tb-lane); align-content: flex-start; }
.tb-lane.tb-over { outline: 2px dashed var(--tb-pen); outline-offset: -4px; }
.tb-lane.tb-target { cursor: pointer; }
.tb-card { position: relative; width: 88px; display: flex; flex-direction: column; gap: 2px; cursor: grab;
  border-radius: 4px; touch-action: manipulation; user-select: none; -webkit-user-select: none;
  -webkit-touch-callout: none; }
.tb-readonly .tb-card { cursor: pointer; }
.tb-cover { width: 88px; height: 88px; border-radius: 3px; border: 1px solid var(--tb-hair); overflow: hidden;
  background: var(--tb-empty); display: flex; align-items: center; justify-content: center; }
.tb-cover img { width: 100%; height: 100%; object-fit: cover; display: block; -webkit-user-drag: none; }
.tb-cover span { padding: 4px; font-size: .85rem; font-weight: 600; text-align: center; line-height: 1.15;
  overflow: hidden; display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical;
  overflow-wrap: anywhere; hyphens: auto; }
.tb-name { font-size: .95rem; line-height: 1.2; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2;
  -webkit-box-orient: vertical; word-break: break-word; }
.tb-x { position: absolute; top: 3px; right: 3px; width: 1.6rem; height: 1.6rem; padding: 0; border-radius: 999px;
  border: 1px solid var(--tb-hair); background: var(--tb-paper); color: var(--tb-red); font: 700 1.1rem/1 inherit;
  cursor: pointer; display: flex; align-items: center; justify-content: center; }
.tb-x:hover { border-color: var(--tb-red); }
.tb-x:focus-visible { outline: 2px solid var(--tb-pen); outline-offset: 1px; }
.tb-readonly .tb-x { display: none; }
.tb-removed { display: flex; flex-wrap: wrap; gap: .6rem; align-items: center; margin: .5rem 0 0; color: var(--tb-pencil); }
.tb-badge { position: absolute; top: 64px; right: 3px; min-width: 1.6rem; padding: 0 .35rem; border-radius: 999px;
  background: var(--tb-paper); color: var(--tb-ink); border: 1px solid var(--tb-hair); font-size: .85rem;
  font-weight: 700; text-align: center; line-height: 1.35rem; font-feature-settings: "tnum"; }
.tb-card.tb-sel .tb-cover, .tb-card.tb-held .tb-cover { outline: 3px solid var(--tb-pen); outline-offset: 1px; }
.tb-card.tb-dragging { opacity: .35; }
.tb-ghost { position: fixed; z-index: 10000; pointer-events: none; opacity: .85; width: 88px; }
.tb-mark { width: 3px; align-self: stretch; min-height: 88px; background: var(--tb-pen); border-radius: 2px; }
.tb-poolhead { display: flex; flex-wrap: wrap; gap: .6rem; align-items: end; margin: 1rem 0 .4rem; }
.tb-poolhead h5 { margin: 0 .6rem 0 0; font-size: 1.15rem; font-weight: 700; }
.tb-poolhead label { display: flex; flex-direction: column; gap: .2rem; }
.tb-poolhead input, .tb-poolhead select, .tb-edit input[type=text] { font: inherit; min-height: 2.5rem;
  padding: .2rem .6rem; border: 1px solid light-dark(#b8c2cf, #4a5363); border-radius: 4px;
  background: var(--tb-paper); color: var(--tb-ink); }
.tb-pool { border: 1px solid var(--tb-hair); border-radius: 4px; }
.tb-pool .tb-lane { min-height: 6rem; }
.tb-edit { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; padding: .5rem .6rem;
  background: var(--tb-paper); border-top: 1px solid var(--tb-hair); grid-column: 1 / -1; }
.tb-edit input[type=color] { width: 3rem; height: 2.5rem; padding: 0; border: 1px solid var(--tb-hair);
  border-radius: 4px; background: none; }
.tb-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 640px) {
  .tb-row { grid-template-columns: 4.2rem 1fr; }
  .tb-card, .tb-cover, .tb-ghost { width: 72px; }
  .tb-cover { height: 72px; }
  .tb-badge { top: 48px; }
  .tb-lane { min-height: 5.6rem; }
}
"""

_JS = r"""
export default function (component) {
  const { data, parentElement, setStateValue } = component;
  const root = parentElement.querySelector(".tb-root");
  const S = root.__tb || (root.__tb = { rev: null, cards: new Map(), cleanup: [] });
  S.games = (data && data.games) || {};
  S.readonly = !!(data && data.readonly);
  S.storage = data && data.storage_key ? "bggtools.tier." + data.storage_key : "";
  S.sendState = setStateValue;

  const clone = (b) => JSON.parse(JSON.stringify(b));
  const name = (id) => (S.games[id] && S.games[id].n) || ("Game " + id);

  // ── state changes ──────────────────────────────────────────────────────────
  function commit(fn, msg) {
    S.undo.push(clone(S.board)); if (S.undo.length > 200) S.undo.shift();
    S.redo = [];
    fn(S.board);
    after(msg);
  }
  function after(msg) {
    if (S.storage) { try { localStorage.setItem(S.storage, JSON.stringify(S.board)); } catch (e) {} }
    clearTimeout(S.timer);
    S.timer = setTimeout(() => S.sendState("board", Object.assign(clone(S.board), { rev: S.rev })), 700);
    render();
    if (msg) say(msg);
  }
  function undo() { if (!S.undo.length) return; S.redo.push(clone(S.board)); S.board = S.undo.pop(); after("Undone."); }
  function redo() { if (!S.redo.length) return; S.undo.push(clone(S.board)); S.board = S.redo.pop(); after("Redone."); }

  // where a game is: {t: tier index or -1 for the pool, i: index}
  function find(b, id) {
    for (let t = 0; t < b.tiers.length; t++) { const i = b.tiers[t].items.indexOf(id); if (i >= 0) return { t, i }; }
    const i = b.pool.indexOf(id); return i >= 0 ? { t: -1, i } : null;
  }
  const list = (b, t) => (t < 0 ? b.pool : b.tiers[t].items);
  const tierName = (t) => (t < 0 ? "Not ranked" : (S.board.tiers[t].name || "Tier " + (t + 1)));
  function move(id, t, i) {
    commit((b) => {
      const at = find(b, id); if (!at) return;
      list(b, at.t).splice(at.i, 1);
      const dst = list(b, t);
      if (i == null || i > dst.length) i = dst.length;
      dst.splice(i, 0, id);
    }, `${name(id)} moved to ${tierName(t)}.`);
  }

  // ── building the DOM ───────────────────────────────────────────────────────
  function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn(text, onclick, label) {
    const b = el("button", "tb-btn", text); b.type = "button"; b.onclick = onclick;
    if (label) b.setAttribute("aria-label", label); return b;
  }

  function build() {
    root.textContent = "";
    root.classList.toggle("tb-readonly", S.readonly);
    S.live = el("div", "tb-sr"); S.live.setAttribute("aria-live", "polite"); S.live.setAttribute("role", "status");
    root.appendChild(S.live);
    if (!S.readonly) {
      const tools = el("div", "tb-tools");
      S.bUndo = btn("Undo", undo); S.bRedo = btn("Redo", redo);
      S.bUndo.title = "Undo the last change (Ctrl+Z)";
      S.bRedo.title = "Redo: bring back what Undo took away (Ctrl+Shift+Z)";
      tools.append(S.bUndo, S.bRedo,
        btn("Add tier", () => commit((b) => b.tiers.push({ name: "New", color: "#d3d9e1", items: [] }), "Tier added at the bottom.")),
        btn("Reset", () => commit((b) => {
          const all = b.tiers.flatMap((t) => t.items).concat(b.pool);
          b.tiers = [["S", "#ff7f7f"], ["A", "#ffbf7f"], ["B", "#ffdf7f"], ["C", "#ffff7f"], ["D", "#bfff7f"], ["F", "#7fbfff"]]
            .map(([n, c]) => ({ name: n, color: c, items: [] }));
          b.pool = all.concat(b.removed || []); b.removed = [];
        }, "Every game is back in Not ranked, the ones you took off too. Undo brings your tiers back.")));
      root.appendChild(tools);
    }
    S.detail = el("div", "tb-detail"); root.appendChild(S.detail);
    S.boardEl = el("div", "tb-board"); root.appendChild(S.boardEl);
    if (!S.readonly) {
      const head = el("div", "tb-poolhead");
      head.appendChild(el("h5", "", "Not ranked"));
      const q = el("label", "", "Search"); const qi = el("input"); qi.type = "search"; qi.value = S.query;
      qi.placeholder = "Game name"; qi.oninput = () => { S.query = qi.value; render(); }; q.appendChild(qi);
      const so = el("label", "", "Sort by"); const ss = el("select");
      [["name", "Name"], ["first", "First played"], ["plays", "Most played"], ["rank", "BGG rank"]].forEach(([v, t]) => {
        const o = el("option", "", t); o.value = v; ss.appendChild(o); });
      ss.value = S.sort; ss.onchange = () => { S.sort = ss.value; render(); }; so.appendChild(ss);
      head.append(q, so);
      root.appendChild(head);
      S.poolWrap = el("div", "tb-pool"); root.appendChild(S.poolWrap);
      S.removedEl = el("div", "tb-removed"); root.appendChild(S.removedEl);
    }
    root.onkeydown = onKey;
    render();
  }

  function card(id) {
    let c = S.cards.get(id);
    const g = S.games[id] || {};
    if (!c) {
      c = el("div", "tb-card"); c.tabIndex = 0; c.setAttribute("role", "button"); c.dataset.id = id;
      const cover = el("div", "tb-cover");
      if (g.t) {
        const img = el("img"); img.loading = "lazy"; img.decoding = "async"; img.alt = ""; img.src = g.t;
        img.draggable = false;
        img.onerror = () => { cover.textContent = ""; cover.appendChild(el("span", "", name(id))); };
        cover.appendChild(img);
      } else cover.appendChild(el("span", "", name(id)));
      c.appendChild(cover);
      if (g.p) { const bd = el("span", "tb-badge", String(g.p)); bd.setAttribute("aria-hidden", "true"); c.appendChild(bd); }
      if (!S.readonly) {
        const x = el("button", "tb-x", "\u00d7"); x.type = "button"; x.tabIndex = -1;
        x.title = "Don't rank this game"; x.setAttribute("aria-label", `Don't rank ${name(id)}`);
        x.addEventListener("pointerdown", (e) => e.stopPropagation());
        x.onclick = (e) => { e.stopPropagation(); drop_(id); };
        c.appendChild(x);
      }
      c.appendChild(el("span", "tb-name", name(id)));
      c.addEventListener("pointerdown", onDown);
      c.addEventListener("contextmenu", (e) => { if (S.press) e.preventDefault(); });
      S.cards.set(id, c);
    }
    c.classList.toggle("tb-sel", S.sel === id);
    c.classList.toggle("tb-held", !!(S.held && S.held.id === id));
    return c;
  }

  function sortedPool() {
    const q = S.query.trim().toLowerCase();
    let ids = S.board.pool.filter((id) => !q || name(id).toLowerCase().includes(q));
    const G = (id) => S.games[id] || {};
    const byName = (a, b) => name(a).localeCompare(name(b));
    const keyed = {
      name: byName,
      first: (a, b) => ((G(a).f || "9999") < (G(b).f || "9999") ? -1 : (G(a).f || "9999") > (G(b).f || "9999") ? 1 : byName(a, b)),
      plays: (a, b) => ((G(b).p || 0) - (G(a).p || 0)) || byName(a, b),
      rank: (a, b) => ((G(a).r || 1e9) - (G(b).r || 1e9)) || byName(a, b),
    };
    return ids.sort(keyed[S.sort] || byName);
  }

  function lane(t, ids) {
    const ln = el("div", "tb-lane"); ln.dataset.tier = t;
    ln.setAttribute("role", "list"); ln.setAttribute("aria-label", tierName(t));
    if (S.sel != null && !S.readonly) {
      ln.classList.add("tb-target"); ln.tabIndex = -1;
      ln.onclick = (e) => { if (e.target.closest(".tb-card")) return; const id = S.sel; S.sel = null; move(id, t); };
    }
    const n = ids.length;
    ids.forEach((id, i) => {
      const c = card(id);
      const np = (S.games[id] || {}).p || 0;
      c.setAttribute("aria-label", `${name(id)}, ${np} ${np === 1 ? "play" : "plays"}, ${tierName(t)}, ${i + 1} of ${n}`);
      ln.appendChild(c);
    });
    return ln;
  }

  function drop_(id) {                          // take a game off the list (× or Delete)
    commit((b) => {
      const at = find(b, id); if (!at) return;
      list(b, at.t).splice(at.i, 1);
      (b.removed = b.removed || []).push(id);
    }, `${name(id)} taken off the list. Undo or Reset brings it back.`);
    if (S.sel === id) S.sel = null;
  }

  function render() {
    if (!S.boardEl) return;
    const b = S.board;
    S.boardEl.textContent = "";
    b.tiers.forEach((tier, t) => {
      const row = el("div", "tb-row");
      const lab = el("button", "tb-label", tier.name || " ");
      lab.type = "button"; lab.style.background = tier.color;
      lab.style.color = ink(tier.color);
      if (S.readonly) { lab.disabled = true; }
      else {
        lab.setAttribute("aria-label", `Tier ${tier.name}: ${tier.items.length} games. Edit tier`);
        lab.onclick = () => {
          if (S.sel != null) { const id = S.sel; S.sel = null; move(id, t); return; }
          S.editing = S.editing === t ? -1 : t; render();
        };
      }
      row.append(lab, lane(t, tier.items));
      if (S.editing === t && !S.readonly) row.appendChild(editor(t));
      S.boardEl.appendChild(row);
    });
    if (S.poolWrap) { S.poolWrap.textContent = ""; S.poolWrap.appendChild(lane(-1, sortedPool())); }
    if (S.removedEl) {
      S.removedEl.textContent = "";
      const n = (b.removed || []).length;
      if (n) {
        S.removedEl.appendChild(el("span", "", `${n} ${n === 1 ? "game" : "games"} taken off the list.`));
        S.removedEl.appendChild(btn("Put them back", () => commit((bb) => { bb.pool = bb.pool.concat(bb.removed); bb.removed = []; },
          "The games you took off are back in Not ranked.")));
      }
    }
    if (S.bUndo) { S.bUndo.disabled = !S.undo.length; S.bRedo.disabled = !S.redo.length; }
    showDetail();
    if (S.focus != null) { const c = S.cards.get(S.focus); S.focus = null; if (c) c.focus({ preventScroll: false }); }
  }

  function editor(t) {
    const tier = S.board.tiers[t];
    const box = el("div", "tb-edit");
    const nl = el("label", "", "Name "); const ni = el("input"); ni.type = "text"; ni.value = tier.name; ni.maxLength = 40;
    ni.onchange = () => commit((b) => { b.tiers[t].name = ni.value; }, "Tier renamed.");
    nl.appendChild(ni);
    const cl = el("label", "", "Colour "); const ci = el("input"); ci.type = "color"; ci.value = tier.color;
    ci.onchange = () => commit((b) => { b.tiers[t].color = ci.value; }, "Tier colour changed.");
    cl.appendChild(ci);
    const swap = (d) => commit((b) => { const [x] = b.tiers.splice(t, 1); b.tiers.splice(t + d, 0, x); S.editing = t + d; },
      d < 0 ? "Tier moved up." : "Tier moved down.");
    const up = btn("Move up", () => swap(-1)); up.disabled = t === 0;
    const dn = btn("Move down", () => swap(1)); dn.disabled = t === S.board.tiers.length - 1;
    const del = btn("Delete tier", () => commit((b) => { const [x] = b.tiers.splice(t, 1); b.pool = x.items.concat(b.pool); S.editing = -1; },
      `Tier ${tier.name} deleted; its games are back in Not ranked.`));
    const done = btn("Done", () => { S.editing = -1; render(); });
    box.append(nl, cl, up, dn, del, done);
    return box;
  }

  function fmt(d) { return d ? d.replace(/-/g, "/") : "never"; }
  function showDetail() {
    const id = S.held ? S.held.id : S.sel;
    S.detail.textContent = "";
    if (id == null) {
      S.detail.appendChild(el("span", "tb-hint", S.readonly ? "Click a game for its details."
        : "Click or tap a game for its details."));
      return;
    }
    const g = S.games[id] || {};
    S.detail.appendChild(el("b", "", name(id)));
    const plays = (n) => `${n || 0} ${n === 1 ? "play" : "plays"}`;
    const bits = [plays(g.p)];
    if (g.p) bits.push(`first played ${fmt(g.f)}`, `last played ${fmt(g.l)}`);
    if (g.y) bits.push(`published ${g.y}`);
    if (g.r) bits.push(`BGG rank ${g.r}`);
    S.detail.appendChild(document.createTextNode(" · " + bits.join(" · ") + " · "));
    const a = el("a", "", "Open on BGG"); a.href = `https://boardgamegeek.com/boardgame/${id}`; a.target = "_blank"; a.rel = "noopener";
    S.detail.appendChild(a);
    if (S.held) S.detail.appendChild(el("span", "tb-hint", " · Arrows move it, Space drops it, Escape cancels."));
    else if (!S.readonly) S.detail.appendChild(el("span", "tb-hint", " · Now tap a tier to move it there."));
  }

  function ink(hex) {
    const ch = (k) => { const c = parseInt(hex.substr(k, 2), 16) / 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
    if (!/^#[0-9a-f]{6}$/i.test(hex)) return "#20242c";
    const L = 0.2126 * ch(1) + 0.7152 * ch(3) + 0.0722 * ch(5);
    return (L + 0.05) / (0.0177 + 0.05) >= 1.05 / (L + 0.05) ? "#20242c" : "#ffffff";
  }
  function say(msg) { S.live.textContent = ""; setTimeout(() => { S.live.textContent = msg; }, 30); }

  // ── tap / click ────────────────────────────────────────────────────────────
  function tap(id) {
    if (S.held) return;
    S.sel = S.sel === id ? null : id;
    if (S.sel != null) say(`${name(id)} selected. ${S.readonly ? "" : "Tap a tier to move it there."}`);
    render();
  }

  // ── keyboard ───────────────────────────────────────────────────────────────
  function onKey(e) {
    if (e.target.closest("input, select, .tb-edit")) return;
    if (!S.readonly && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
      e.preventDefault(); (e.shiftKey ? redo : undo)(); return; }
    const c = e.target.closest(".tb-card"); if (!c) return;
    const id = Number(c.dataset.id);
    if (S.readonly) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); tap(id); } return; }
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      if (S.held) {
        const h = S.held; S.held = null; S.focus = id;
        S.undo.push(h.before); S.redo = []; after(`${name(id)} dropped in ${tierName(find(S.board, id).t)}.`);
      } else {
        S.held = { id, before: clone(S.board) }; S.sel = null; S.focus = id;
        render(); say(`${name(id)} picked up in ${tierName(find(S.board, id).t)}. Arrows move it, Space drops it.`);
      }
      return;
    }
    if ((e.key === "Delete" || e.key === "Backspace") && !S.held) { e.preventDefault(); drop_(id); return; }
    if (e.key === "Escape" && S.held) {
      e.preventDefault(); S.board = S.held.before; S.held = null; S.focus = id; render(); say("Move cancelled."); return; }
    if (!S.held || !e.key.startsWith("Arrow")) return;
    e.preventDefault();
    const b = S.board, at = find(b, id), rows = b.tiers.length;
    let t = at.t, i = at.i;
    if (e.key === "ArrowLeft") i = Math.max(0, i - 1);
    else if (e.key === "ArrowRight") i = Math.min(list(b, t).length - 1, i + 1);
    else {
      const order = [...b.tiers.keys(), -1];          // tiers top to bottom, then the pool
      let k = order.indexOf(t) + (e.key === "ArrowUp" ? -1 : 1);
      k = Math.max(0, Math.min(order.length - 1, k)); t = order[k];
      if (t === at.t) return;
      i = Math.min(at.i, list(b, t).length);
    }
    list(b, at.t).splice(at.i, 1); list(b, t).splice(i, 0, id);
    S.focus = id; render();
    say(`${tierName(t)}, position ${i + 1} of ${list(b, t).length}.`);
  }

  // ── pointer drag (mouse, pen; touch after a long press) ────────────────────
  function onDown(e) {
    if (e.button !== 0 || S.held) return;
    const c = e.currentTarget, id = Number(c.dataset.id);
    const p = S.press = { id, c, x: e.clientX, y: e.clientY, pid: e.pointerId, type: e.pointerType, active: false, timer: null };
    if (!S.readonly && p.type === "touch") p.timer = setTimeout(() => { if (S.press === p) start(p, p.x, p.y); }, 280);
    const mv = (ev) => {
      if (ev.pointerId !== p.pid) return;
      if (!p.active) {
        const far = Math.hypot(ev.clientX - p.x, ev.clientY - p.y) > 6;
        if (far && p.type === "touch") { clearTimeout(p.timer); end(); return; }   // the finger is scrolling
        if (far && !S.readonly) start(p, ev.clientX, ev.clientY);
        return;
      }
      ev.preventDefault(); drag(p, ev.clientX, ev.clientY);
    };
    const up = (ev) => {
      if (ev.pointerId !== p.pid) return;
      clearTimeout(p.timer);
      if (p.active) drop(p, ev.type === "pointercancel"); else if (ev.type === "pointerup") tap(id);
      end();
    };
    const end = () => {
      window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up); if (S.press === p) S.press = null;
    };
    window.addEventListener("pointermove", mv, { passive: false });
    window.addEventListener("pointerup", up); window.addEventListener("pointercancel", up);
  }
  // while a touch drag is active, stop the page from scrolling under the finger
  if (!S.touchGuard) {
    S.touchGuard = (ev) => { if (S.press && S.press.active) ev.preventDefault(); };
    document.addEventListener("touchmove", S.touchGuard, { passive: false });
  }

  function start(p, x, y) {
    p.active = true; S.sel = null;
    p.ghost = p.c.cloneNode(true); p.ghost.className = "tb-card tb-ghost"; document.body.appendChild(p.ghost);
    p.c.classList.add("tb-dragging");
    p.scroller = scroller(root);
    drag(p, x, y);
    say(`${name(p.id)} picked up.`);
  }
  function scroller(node) {
    for (let n = node.parentElement; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (/(auto|scroll)/.test(s.overflowY) && n.scrollHeight > n.clientHeight) return n;
    }
    return document.scrollingElement;
  }
  function target(x, y) {
    const hit = document.elementFromPoint(x, y);
    const ln = hit && hit.closest && hit.closest(".tb-lane");
    if (!ln || !root.contains(ln)) {
      const lab = hit && hit.closest && hit.closest(".tb-label");
      if (lab && root.contains(lab)) return { lane: lab.nextSibling, t: Number(lab.nextSibling.dataset.tier), i: null };
      return null;
    }
    const t = Number(ln.dataset.tier);
    const cards = [...ln.querySelectorAll(".tb-card:not(.tb-dragging)")];
    let i = cards.length;
    for (let k = 0; k < cards.length; k++) {
      const r = cards[k].getBoundingClientRect();
      if (y < r.top) { i = k; break; }
      if (y <= r.bottom && x < r.left + r.width / 2) { i = k; break; }
    }
    return { lane: ln, t, i, before: cards[i] || null };
  }
  function drag(p, x, y) {
    p.ghost.style.left = (x - 44) + "px"; p.ghost.style.top = (y - 44) + "px";
    const tg = target(x, y);
    root.querySelectorAll(".tb-over").forEach((n) => n.classList.remove("tb-over"));
    if (S.mark) S.mark.remove();
    p.tg = tg;
    if (tg && tg.lane) {
      tg.lane.classList.add("tb-over");
      if (tg.i != null && !(tg.t === -1)) {
        S.mark = S.mark || el("div", "tb-mark");
        tg.lane.insertBefore(S.mark, tg.before || null);
      }
    }
    // scroll the page when the card nears the top or bottom edge
    const edge = 70, h = window.innerHeight;
    const dy = y < edge ? -(edge - y) / 3 : y > h - edge ? (y - (h - edge)) / 3 : 0;
    cancelAnimationFrame(S.raf);
    if (dy && p.scroller) S.raf = requestAnimationFrame(() => { p.scroller.scrollBy(0, dy); if (p.active) drag(p, x, y); });
  }
  function drop(p, cancelled) {
    cancelAnimationFrame(S.raf);
    p.ghost && p.ghost.remove(); p.c.classList.remove("tb-dragging");
    if (S.mark) { S.mark.remove(); S.mark = null; }
    root.querySelectorAll(".tb-over").forEach((n) => n.classList.remove("tb-over"));
    const tg = p.tg;
    if (cancelled || !tg) { say("Move cancelled."); render(); return; }
    // tg.i counts the lane's cards without the dragged one: its index once it's taken out.
    // The pool is sorted for display, so a card dropped there just joins it.
    move(p.id, tg.t, tg.t === -1 ? null : tg.i);
  }

  // ── mount / update (after the definitions above) ──────────────────────────
  if (S.rev !== data.rev) {                    // Python sent a new board: start from it
    S.rev = data.rev;
    S.board = clone(data.board); S.board.removed = S.board.removed || [];
    S.undo = []; S.redo = []; S.sel = null; S.held = null; S.editing = -1;
    S.query = S.query || ""; S.sort = S.sort || "name";
    if (data.restore && S.storage) {           // a board saved in this browser wins
      let saved = null;
      try { saved = JSON.parse(localStorage.getItem(S.storage) || "null"); } catch (e) { saved = null; }
      // state, not a trigger (a trigger set while mounting is lost); it names its board
      if (saved && Array.isArray(saved.tiers)) setStateValue("restored", Object.assign(saved, { key: data.storage_key }));
    }
    build();
  } else {
    render();
  }

  return () => { clearTimeout(S.timer); };
}
"""

_board = st.components.v2.component(
    "bgg_tools.tier_board", html=_HTML, css=_CSS, js=_JS, isolate_styles=False,
)


def tier_board(board: dict, games: dict, rev: int, key: str, storage_key: str = "",
               readonly: bool = False, restore: bool = False):
    """Draw the board. Returns the component result: ``.board`` (the user's board,
    with the ``rev`` it was made from) and ``.restored`` (a board saved in this browser).

    ``games``: ``{objectid: {"n": name, "t": cover url, "p": plays, "f": first play
    "YYYY-MM-DD", "l": last play, "r": rank, "y": year}}`` (keys as strings).
    """
    return _board(
        data={"board": board, "games": games, "rev": rev, "storage_key": storage_key,
              "readonly": readonly, "restore": restore},
        key=key, default={"board": None, "restored": None},
        on_board_change=lambda: None, on_restored_change=lambda: None,
    )
