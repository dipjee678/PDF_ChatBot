// Ask the Book: front end for /api/chat.
// The conversation is kept in localStorage so a reload doesn't lose it.

const $ = (sel, root = document) => root.querySelector(sel);
const app = $("#app");
const thread = $("#thread");
const form = $("#composer");
const input = $("#question");
const sendBtn = $("#send");
const evidenceBody = $("#evidence-body");
const STORE = "ask-the-book:v1";
const narrow = window.matchMedia("(max-width: 1279px)");
const phone = window.matchMedia("(max-width: 859px)");

let history = [];
try { history = JSON.parse(localStorage.getItem(STORE)) || []; } catch { history = []; }

const icon = (name) => `<svg class="i" aria-hidden="true"><use href="#i-${name}"/></svg>`;
const KIND = { table: "Table", figure: "Figure", formula: "Equation", text: "Passage" };
const KIND_ICON = { table: "table", figure: "image", formula: "calc", text: "file" };

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Just enough markdown for what the model writes: paragraphs, "- " lists, **bold**.
function renderText(text) {
  return text.trim().split(/\n{2,}/).map((block) => {
    const lines = block.split("\n");
    if (lines.every((l) => /^\s*[-•*]\s+/.test(l))) {
      return "<ul>" + lines.map((l) => `<li>${inline(l.replace(/^\s*[-•*]\s+/, ""))}</li>`).join("") + "</ul>";
    }
    return `<p>${lines.map(inline).join("<br>")}</p>`;
  }).join("");
}
function inline(s) {
  return escapeHtml(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
}

function clock(ts) {
  if (!ts) return "";
  return new Date(ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

// ------------------------------------------------------------ panels

function isOpen(which) { return app.classList.contains(`${which}-open`); }

function setEvidenceVisible(show) {
  if (narrow.matches) {
    app.classList.toggle("evidence-open", show);
  } else {
    app.classList.toggle("evidence-hidden", !show);
  }
  $("#toggle-evidence").setAttribute("aria-expanded", String(show));
  syncScrim();
}
function evidenceVisible() {
  return narrow.matches ? isOpen("evidence") : !app.classList.contains("evidence-hidden");
}

function setSidebarOpen(open) {
  app.classList.toggle("sidebar-open", open);
  $("#open-sidebar").setAttribute("aria-expanded", String(open));
  syncScrim();
  if (open) $("#outline-filter").focus();
}

function syncScrim() {
  const show = (phone.matches && isOpen("sidebar")) || (narrow.matches && isOpen("evidence"));
  $("#scrim").hidden = !show;
}

$("#toggle-evidence").addEventListener("click", () => setEvidenceVisible(!evidenceVisible()));
$("#close-evidence").addEventListener("click", () => setEvidenceVisible(false));
$("#open-sidebar").addEventListener("click", () => setSidebarOpen(true));
$("#close-sidebar").addEventListener("click", () => setSidebarOpen(false));
$("#scrim").addEventListener("click", () => { setSidebarOpen(false); setEvidenceVisible(false); });
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || viewer.open) return;
  if (isOpen("sidebar")) setSidebarOpen(false);
  else if (narrow.matches && isOpen("evidence")) setEvidenceVisible(false);
});
narrow.addEventListener("change", () => {
  app.classList.remove("evidence-open", "evidence-hidden");
  $("#toggle-evidence").setAttribute("aria-expanded", String(!narrow.matches));
  syncScrim();
});
function fitPlaceholder() {
  input.placeholder = phone.matches ? "Ask about the book…" : "Ask about a topic, table, figure or calculation…";
}
phone.addEventListener("change", () => { setSidebarOpen(false); fitPlaceholder(); });
fitPlaceholder();
if (narrow.matches) $("#toggle-evidence").setAttribute("aria-expanded", "false");

// ------------------------------------------------------------ evidence

function emptyEvidence(title, text) {
  evidenceBody.innerHTML = `<div class="ev-empty">${icon("book")}<strong>${escapeHtml(title)}</strong>${escapeHtml(text)}</div>`;
  $("#evidence-count").textContent = "";
}

function sameSource(a, b) {
  return a && b && a.page === b.page && (a.label || "") === (b.label || "") && a.section === b.section;
}

// Boxes over the part of a table or figure that the answer came from.
// Each mark is [x0, y0, x1, y1] as fractions of the image, so it fits any size.
function marksHtml(marks) {
  if (!marks || !marks.length) return "";
  const pct = (v) => `${(Math.min(1, Math.max(0, v)) * 100).toFixed(2)}%`;
  // the label goes on the topmost box, so it never sits on top of another box
  const top = marks.reduce((best, m, i) => (m[1] < marks[best][1] ? i : best), 0);
  const boxes = marks.map(([x0, y0, x1, y1], i) => {
    const l = x0 - 0.006, t = y0 - 0.008, r = x1 + 0.006, b = y1 + 0.008;
    const tag = i === top ? `<span class="hl-tag${t < 0.12 ? " below" : ""}">Used in the answer</span>` : "";
    return `<span class="hl" style="left:${pct(l)};top:${pct(t)};width:${pct(r - l)};height:${pct(b - t)}">${tag}</span>`;
  });
  return `<span class="hl-layer" aria-hidden="true">${boxes.join("")}</span>`;
}

function marksNote(ev) {
  const n = ev.marks ? ev.marks.length : 0;
  if (!n) return "";
  const what = ev.type === "table" ? (n === 1 ? "row" : "rows") : (n === 1 ? "label" : "labels");
  return `<span class="ev-hl-note"><span class="hl-swatch" aria-hidden="true"></span>${n} ${what} used in the answer</span>`;
}

function showEvidence(items, active) {
  if (!items || !items.length) {
    emptyEvidence("Nothing to show", "The book doesn't answer this one, so there is no page to show.");
    return;
  }
  evidenceBody.innerHTML = "";
  $("#evidence-count").textContent = items.length;
  let activeNode = null;
  for (const ev of items) {
    const type = ev.type in KIND ? ev.type : "text";
    const node = document.createElement("section");
    node.className = "ev";
    const label = ev.label || KIND[type];
    let body;
    if (ev.image) {
      body = `<figure class="ev-figure">
                <button type="button" class="ev-zoom" aria-label="Enlarge ${escapeHtml(label)}">
                  <img src="${escapeHtml(ev.image)}" alt="${escapeHtml(label)}, page ${ev.page} of the book" loading="lazy">
                  ${marksHtml(ev.marks)}
                  <span class="ev-zoom-hint" aria-hidden="true">${icon("zoom-in")}Enlarge</span>
                </button>
              </figure>
              <div class="ev-actions">
                ${marksNote(ev)}
                <button type="button" class="ev-enlarge">${icon("zoom-in")}Enlarge</button>
                <a href="${escapeHtml(ev.image)}" target="_blank" rel="noopener">${icon("external")}New tab</a>
              </div>`;
    } else {
      body = `<p class="ev-text">${escapeHtml(ev.excerpt || ev.caption || "")}</p>`;
    }
    node.innerHTML = `
      <div class="ev-head">
        <span class="tag k-${type}">${icon(KIND_ICON[type])}${KIND[type]}</span>
        <span class="ev-label">${escapeHtml(ev.label ? ev.label.replace(/^\w+\s/, "") : "")}</span>
        <span class="ev-page">p. ${ev.page}</span>
      </div>
      <p class="ev-section">${escapeHtml(ev.section)}</p>
      ${body}`;
    node.querySelectorAll(".ev-zoom, .ev-enlarge").forEach((b) => b.addEventListener("click", () => openViewer({ ...ev, type })));
    if (sameSource(ev, active)) { node.classList.add("active"); activeNode = node; }
    evidenceBody.appendChild(node);
  }
  evidenceBody.scrollTop = 0;
  if (activeNode) activeNode.scrollIntoView({ block: "start" });
}

// ------------------------------------------------------------ image viewer
// "zoom" is relative to the fitted size: 1 = the whole image fits the screen.

const viewer = $("#viewer");
const stage = $("#viewer-stage");
const vImg = $("#viewer-img");
const vCanvas = $("#viewer-canvas");   // the image plus its highlight boxes; this is what gets sized
let zoom = 1;
let fitWidth = 0;

function openViewer(ev) {
  const label = ev.label || KIND[ev.type];
  $("#viewer-tag").className = `tag k-${ev.type}`;
  $("#viewer-tag").innerHTML = `${icon(KIND_ICON[ev.type])}${KIND[ev.type]}`;
  $("#viewer-label").textContent = ev.label ? ev.label.replace(/^\w+\s/, "") : "";
  $("#viewer-meta").textContent = `page ${ev.page} · ${ev.section}`;
  $("#viewer-open").href = ev.image;
  vImg.alt = `${label}, page ${ev.page} of the book`;
  zoom = 1;
  vCanvas.querySelector(".hl-layer")?.remove();
  vCanvas.insertAdjacentHTML("beforeend", marksHtml(ev.marks));
  vCanvas.style.width = "0px";
  vImg.onload = measure;
  vImg.src = ev.image;
  viewer.showModal();
  if (vImg.complete && vImg.naturalWidth) measure();
}

function measure() {
  const pad = 48;
  const w = stage.clientWidth - pad;
  const h = stage.clientHeight - pad;
  fitWidth = Math.max(80, Math.min(w, h * (vImg.naturalWidth / vImg.naturalHeight)));
  applyZoom();
}

function applyZoom() {
  vCanvas.style.width = `${Math.round(fitWidth * zoom)}px`;
  $("#viewer-zoom").textContent = `${Math.round(zoom * 100)}%`;
  stage.classList.toggle("pannable", stage.scrollWidth > stage.clientWidth || stage.scrollHeight > stage.clientHeight);
  $("#viewer-out").disabled = zoom <= 0.5;
  $("#viewer-in").disabled = zoom >= 4;
}

// zoom around a point of the stage (its centre unless a pointer position is given)
function setZoom(next, x = stage.clientWidth / 2, y = stage.clientHeight / 2) {
  next = Math.min(4, Math.max(0.5, next));
  if (next === zoom) return;
  const rect = vImg.getBoundingClientRect();
  const srect = stage.getBoundingClientRect();
  const fx = (srect.left + x - rect.left) / rect.width;
  const fy = (srect.top + y - rect.top) / rect.height;
  zoom = next;
  applyZoom();
  const nrect = vImg.getBoundingClientRect();
  stage.scrollLeft += nrect.left + fx * nrect.width - (srect.left + x);
  stage.scrollTop += nrect.top + fy * nrect.height - (srect.top + y);
}

$("#viewer-in").addEventListener("click", () => setZoom(zoom * 1.25));
$("#viewer-out").addEventListener("click", () => setZoom(zoom / 1.25));
$("#viewer-fit").addEventListener("click", () => { zoom = 1; applyZoom(); });
$("#viewer-close").addEventListener("click", () => viewer.close());
viewer.addEventListener("close", () => { vImg.removeAttribute("src"); });

viewer.addEventListener("keydown", (e) => {
  if (e.key === "+" || e.key === "=") { e.preventDefault(); setZoom(zoom * 1.25); }
  else if (e.key === "-" || e.key === "_") { e.preventDefault(); setZoom(zoom / 1.25); }
  else if (e.key === "0") { e.preventDefault(); zoom = 1; applyZoom(); }
});

vImg.addEventListener("dblclick", (e) => {
  const s = stage.getBoundingClientRect();
  setZoom(zoom > 1 ? 1 : 2, e.clientX - s.left, e.clientY - s.top);
});

stage.addEventListener("wheel", (e) => {
  if (!e.ctrlKey) return;                 // plain wheel scrolls; ctrl/pinch zooms
  e.preventDefault();
  const s = stage.getBoundingClientRect();
  setZoom(zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1), e.clientX - s.left, e.clientY - s.top);
}, { passive: false });

// click on the dark area around the image closes it
stage.addEventListener("click", (e) => { if (e.target === stage && !stage.dataset.dragged) viewer.close(); });

// drag to move when the image is bigger than the screen
let drag = null;
stage.addEventListener("pointerdown", (e) => {
  if (!stage.classList.contains("pannable") || e.button !== 0) return;
  drag = { x: e.clientX, y: e.clientY, left: stage.scrollLeft, top: stage.scrollTop, moved: false };
  stage.setPointerCapture(e.pointerId);
});
stage.addEventListener("pointermove", (e) => {
  if (!drag) return;
  const dx = e.clientX - drag.x;
  const dy = e.clientY - drag.y;
  if (Math.abs(dx) + Math.abs(dy) > 3) { drag.moved = true; stage.classList.add("dragging"); }
  stage.scrollLeft = drag.left - dx;
  stage.scrollTop = drag.top - dy;
});
function endDrag() {
  if (!drag) return;
  if (drag.moved) { stage.dataset.dragged = "1"; setTimeout(() => delete stage.dataset.dragged, 0); }
  drag = null;
  stage.classList.remove("dragging");
}
stage.addEventListener("pointerup", endDrag);
stage.addEventListener("pointercancel", endDrag);
window.addEventListener("resize", () => { if (viewer.open && vImg.naturalWidth) measure(); });

// ------------------------------------------------------------ conversation

function newTurn(question) {
  $("#welcome")?.remove();
  const node = $("#tpl-turn").content.firstElementChild.cloneNode(true);
  $(".ask-text", node).textContent = question;
  thread.appendChild(node);
  return node;
}

function selectTurn(node) {
  thread.querySelectorAll(".turn.selected").forEach((n) => n.classList.remove("selected"));
  node.classList.add("selected");
}

function fillTurn(node, item) {
  const body = $(".reply-body", node);
  const tag = $(".reply-tag", node);
  node.classList.remove("thinking", "unknown", "error", "calc");
  $(".reply-time", node).textContent = clock(item.at);

  if (item.pending) {
    node.classList.add("thinking");
    tag.textContent = "Reading the book";
    body.innerHTML = `<div class="thinking-label"><span class="spinner" aria-hidden="true"></span>Searching the tables, figures and text…</div>
      <div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div>`;
    return;
  }

  if (item.error) {
    node.classList.add("error");
    tag.textContent = "Something went wrong";
    body.innerHTML = `<p class="error-text">${escapeHtml(item.error)}</p>
      <button class="btn retry" type="button">${icon("retry")}Try again</button>`;
    $(".retry", body).addEventListener("click", () => { node.remove(); ask(item.question); });
    return;
  }

  const res = item.result;
  const calc = res.calculation && !res.calculation.error;
  if (res.decision === "not_in_book") { node.classList.add("unknown"); tag.textContent = "Not in the book"; }
  else if (calc) { node.classList.add("calc"); tag.textContent = "Worked out from the book"; }
  else tag.textContent = "Answer";

  // calculator answers come back as "<result>\n\nWorking:\n<steps>"
  const [main, working] = res.answer.split(/\n\nWorking:\n/);
  let html = `<div class="prose">${renderText(main)}</div>`;
  if (working) {
    html += `<details class="working" open><summary>${icon("calc")}Working</summary><pre>${escapeHtml(working)}</pre></details>`;
  }
  body.innerHTML = html;

  const evidence = res.evidence || [];
  if (res.sources.length) {
    const wrap = document.createElement("div");
    wrap.className = "sources";
    wrap.innerHTML = `<span class="sources-label">Sources</span>`;
    for (const s of res.sources) {
      const type = s.type in KIND ? s.type : "text";
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "chip";
      chip.title = `${s.label || KIND[type]}, page ${s.page}, ${s.section}`;
      chip.innerHTML = `<span class="kind-dot k-${type}" aria-hidden="true"></span>
        <span class="chip-label">${escapeHtml(s.label || KIND[type])}</span>
        <span class="chip-page">p.${s.page}</span>
        <span class="chip-section">${escapeHtml(s.section)}</span>`;
      chip.addEventListener("click", (e) => {
        e.stopPropagation();
        node.querySelectorAll(".chip.active").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        selectTurn(node);
        showEvidence(evidence.length ? evidence : [s], evidence.find((ev) => sameSource(ev, s)) || s);
        setEvidenceVisible(true);
      });
      wrap.appendChild(chip);
    }
    body.appendChild(wrap);
  }

  const t = res.timings || {};
  const u = res.usage || {};
  const bits = [];
  if (t.total_s != null) bits.push(`${t.total_s.toFixed(1)} s`);
  if (u.input_tokens) bits.push(`${(u.input_tokens + u.output_tokens).toLocaleString()} tokens`);
  if (u.est_cost_usd) bits.push(`$${u.est_cost_usd.toFixed(4)}`);
  if (calc) bits.push("computed in Python");

  const foot = document.createElement("div");
  foot.className = "reply-foot";
  foot.innerHTML = `<span class="stats">${bits.map((b) => `<span>${escapeHtml(b)}</span>`).join("")}</span>
    <button class="icon-btn small copy" type="button" aria-label="Copy the answer" title="Copy the answer">${icon("copy")}</button>`;
  $(".copy", foot).addEventListener("click", async (e) => {
    e.stopPropagation();
    const btn = e.currentTarget;
    const cites = res.sources.map((s) => `${s.label || s.type}, p. ${s.page}, ${s.section}`).join("\n");
    try {
      await navigator.clipboard.writeText(res.answer + (cites ? `\n\nSources:\n${cites}` : ""));
      btn.innerHTML = icon("check");
      setTimeout(() => { btn.innerHTML = icon("copy"); }, 1400);
    } catch { /* clipboard blocked; nothing useful to do */ }
  });
  body.appendChild(foot);

  node.addEventListener("click", (e) => {
    if (e.target.closest("button, a, summary, pre")) return;
    selectTurn(node);
    showEvidence(evidence);
  });
}

// ------------------------------------------------------------ asking

async function ask(question) {
  question = question.trim();
  if (!question || sendBtn.classList.contains("busy")) return;
  const item = { question, pending: true, at: Date.now() };
  const node = newTurn(question);
  fillTurn(node, item);
  node.scrollIntoView({ block: "start", behavior: "smooth" });
  setBusy(true);
  try {
    const r = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const body = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(body.detail || `The server answered with status ${r.status}.`);
    item.result = body;
  } catch (err) {
    item.error = err.message === "Failed to fetch" ? "Couldn't reach the server. Is it still running?" : err.message;
  } finally {
    item.pending = false;
    fillTurn(node, item);
    if (!item.error) {
      selectTurn(node);
      showEvidence(item.result.evidence);
      history.push({ question, result: item.result, at: item.at });
      localStorage.setItem(STORE, JSON.stringify(history.slice(-40)));
    }
    setBusy(false);
    node.scrollIntoView({ block: "start", behavior: "smooth" });
  }
}

function setBusy(busy) {
  sendBtn.classList.toggle("busy", busy);
  sendBtn.setAttribute("aria-label", busy ? "Asking…" : "Ask");
  updateSend();
}
function updateSend() {
  sendBtn.disabled = sendBtn.classList.contains("busy") || !input.value.trim();
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  if (sendBtn.disabled) return;
  const q = input.value;
  input.value = "";
  autosize();
  ask(q);
});

input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    form.requestSubmit();
  }
});

function autosize() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 180) + "px";
  input.style.overflowY = input.scrollHeight > 180 ? "auto" : "hidden";
  const n = input.value.length;
  const counter = $("#counter");
  counter.textContent = n > 700 ? `${n} / 1000` : "";
  counter.className = n > 900 ? "near" : "";
  updateSend();
}
input.addEventListener("input", autosize);

document.querySelectorAll(".suggestion").forEach((b) => b.addEventListener("click", () => ask(b.dataset.q)));

$("#new-chat").addEventListener("click", () => {
  if (history.length && !confirm("Start a new chat? The questions on this page will be cleared.")) return;
  history = [];
  localStorage.removeItem(STORE);
  location.reload();
});

// ------------------------------------------------------------ tables and figures list

let outline = [];
let kind = "table";

function drawOutline() {
  const q = $("#outline-filter").value.trim().toLowerCase();
  const list = $("#outline");
  list.innerHTML = "";
  const shown = outline.filter((it) => it.type === kind &&
    (!q || `${it.label} ${it.caption} ${it.section}`.toLowerCase().includes(q)));
  for (const it of shown) {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    const num = it.label.split(" ")[1];
    const caption = it.caption.replace(/^(Table|Figure)\s+\S+\.?\s*/, "");
    btn.innerHTML = `<span class="num k-${it.type}">${escapeHtml(num)}</span>
      <span><span class="outline-caption">${escapeHtml(caption)}</span>
      <span class="outline-meta">p. ${it.page} · ${escapeHtml(it.section)}</span></span>`;
    btn.addEventListener("click", () => {
      list.querySelectorAll(".current").forEach((b) => b.classList.remove("current"));
      btn.classList.add("current");
      showEvidence([{ ...it, excerpt: it.caption }], it);
      input.value = `What does ${it.label} show?`;
      autosize();
      if (phone.matches) setSidebarOpen(false);
      setEvidenceVisible(true);
      input.focus();
    });
    li.appendChild(btn);
    list.appendChild(li);
  }
  $("#outline-empty").hidden = shown.length > 0 || !outline.length;
}

document.querySelectorAll(".seg button").forEach((tab) => tab.addEventListener("click", () => {
  kind = tab.dataset.kind;
  document.querySelectorAll(".seg button").forEach((t) => t.setAttribute("aria-selected", String(t === tab)));
  drawOutline();
}));
$("#outline-filter").addEventListener("input", drawOutline);

async function loadOutline() {
  try {
    const r = await fetch("/api/outline");
    if (!r.ok) return;
    outline = (await r.json()).items;
    $("#count-table").textContent = outline.filter((i) => i.type === "table").length;
    $("#count-figure").textContent = outline.filter((i) => i.type === "figure").length;
    drawOutline();
  } catch { /* the list is optional */ }
}

async function loadHealth() {
  const box = $("#status");
  const text = $("#status-text");
  try {
    const h = await (await fetch("/health")).json();
    if (h.status === "ok") {
      box.dataset.state = "ok";
      text.textContent = `Ready · ${h.index.chunks} passages`;
      box.title = `Index loaded (${h.index.chunks} passages). Answers by ${h.llm.provider}.`;
    } else {
      box.dataset.state = "bad";
      text.textContent = "Not ready";
      box.title = h.index.error || h.llm.error || "The server is not ready.";
    }
  } catch {
    box.dataset.state = "bad";
    text.textContent = "Offline";
    box.title = "Couldn't reach the server.";
  }
}

// ------------------------------------------------------------ start

for (const h of history) {
  const node = newTurn(h.question);
  fillTurn(node, { question: h.question, result: h.result, at: h.at });
}
if (history.length) {
  const last = thread.lastElementChild;
  selectTurn(last);
  showEvidence(history[history.length - 1].result.evidence);
  last.scrollIntoView({ block: "start" });
} else {
  emptyEvidence("Sources appear here", "Ask a question, or pick a table or figure on the left, to see that part of the page.");
}
updateSend();
loadOutline();
loadHealth();
