// Ask the book — small vanilla front end for /api/chat.
// Keeps the conversation in localStorage so a reload doesn't lose it.

const $ = (sel) => document.querySelector(sel);
const thread = $("#thread");
const form = $("#composer");
const input = $("#question");
const sendBtn = $("#send");
const evidenceBody = $("#evidence-body");
const STORE = "ask-the-book:v1";

let history = [];
try { history = JSON.parse(localStorage.getItem(STORE)) || []; } catch { history = []; }

// ------------------------------------------------------------ rendering

function escapeHtml(s) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Just enough markdown for what the model writes: paragraphs, "- " lists, **bold**.
function renderText(text) {
  const blocks = text.trim().split(/\n{2,}/);
  return blocks.map((block) => {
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

function renderAnswer(res) {
  // Calculator answers come back as "<result>\n\nWorking:\n<steps>"
  const [main, working] = res.answer.split(/\n\nWorking:\n/);
  let html = renderText(main);
  if (working) {
    html += `<div class="working"><span class="working-title">Working</span>${escapeHtml(working)}</div>`;
  }
  return html;
}

function citeText(s) {
  const what = s.label || (s.type === "text" ? "text" : s.type);
  return `<span class="cite-label">${escapeHtml(what)}</span> <span class="page">p.&nbsp;${s.page}</span> · ${escapeHtml(s.section)}`;
}

function showEvidence(items, active) {
  if (!items || !items.length) {
    evidenceBody.className = "evidence-empty";
    evidenceBody.textContent = "No page to show — the book doesn't answer this one.";
    return;
  }
  evidenceBody.className = "";
  evidenceBody.innerHTML = "";
  const ordered = active ? [active, ...items.filter((x) => x !== active)] : items;
  for (const ev of ordered) {
    const box = document.createElement("div");
    box.className = "ev";
    const head = `<div class="ev-head"><b>${escapeHtml(ev.label || ev.type)}</b> · page ${ev.page} · ${escapeHtml(ev.section)}</div>`;
    const body = ev.image
      ? `<img src="${ev.image}" alt="${escapeHtml(ev.label)} from page ${ev.page}" loading="lazy">`
      : `<pre>${escapeHtml(ev.excerpt || "")}</pre>`;
    box.innerHTML = head + body;
    evidenceBody.appendChild(box);
  }
}

function addEntry(item) {
  $("#intro")?.remove();
  const node = $("#tpl-entry").content.firstElementChild.cloneNode(true);
  node.querySelector(".q").textContent = item.question;
  fillEntry(node, item);
  thread.appendChild(node);
  node.scrollIntoView({ block: "start" });
  return node;
}

function fillEntry(node, item) {
  const a = node.querySelector(".a");
  const cites = node.querySelector(".cites");
  const stats = node.querySelector(".stats");
  node.classList.remove("thinking", "unknown", "error");
  cites.innerHTML = "";
  stats.textContent = "";

  if (item.pending) {
    node.classList.add("thinking");
    a.textContent = "Reading the book";
    return;
  }
  if (item.error) {
    node.classList.add("error");
    a.textContent = item.error;
    return;
  }
  const res = item.result;
  if (res.decision === "not_in_book") node.classList.add("unknown");
  a.innerHTML = renderAnswer(res);

  const evidence = res.evidence || [];
  for (const s of res.sources) {
    const li = document.createElement("li");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.innerHTML = citeText(s);
    const match = evidence.find((e) => e.page === s.page && e.label === s.label && e.section === s.section);
    btn.addEventListener("click", () => {
      showEvidence(evidence, match);
      if (window.matchMedia("(max-width: 1180px)").matches && match?.image) toggleInline(node, match);
    });
    li.appendChild(btn);
    cites.appendChild(li);
  }

  const t = res.timings || {};
  const u = res.usage || {};
  const bits = [];
  if (t.total_s != null) bits.push(`${t.total_s.toFixed(1)} s`);
  if (u.input_tokens) bits.push(`${(u.input_tokens + u.output_tokens).toLocaleString()} tokens`);
  if (u.est_cost_usd) bits.push(`≈ $${u.est_cost_usd.toFixed(4)}`);
  if (res.calculation && !res.calculation.error) bits.push("computed in Python");
  stats.textContent = bits.join(" · ");

  node.addEventListener("mouseenter", () => showEvidence(evidence));
}

function toggleInline(node, ev) {
  let box = node.querySelector(".ev-inline");
  if (!box) {
    box = document.createElement("div");
    box.className = "ev-inline";
    node.appendChild(box);
  }
  box.innerHTML = `<img src="${ev.image}" alt="${escapeHtml(ev.label)}">`;
}

// ------------------------------------------------------------ asking

async function ask(question) {
  question = question.trim();
  if (!question) return;
  const item = { question, pending: true };
  const node = addEntry(item);
  setBusy(true);
  try {
    const r = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const body = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(body.detail || `The server answered ${r.status}.`);
    item.result = body;
    showEvidence(body.evidence);
  } catch (err) {
    item.error = err.message === "Failed to fetch" ? "Couldn't reach the server. Is it running?" : err.message;
  } finally {
    item.pending = false;
    fillEntry(node, item);
    if (!item.error) {
      history.push({ question, result: item.result });
      localStorage.setItem(STORE, JSON.stringify(history.slice(-40)));
    }
    setBusy(false);
    node.scrollIntoView({ block: "start" });
  }
}

function setBusy(busy) {
  sendBtn.disabled = busy;
  sendBtn.textContent = busy ? "Asking…" : "Ask";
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
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    form.requestSubmit();
  }
});

function autosize() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 160) + "px";
  input.style.overflowY = input.scrollHeight > 160 ? "auto" : "hidden";
}
input.addEventListener("input", autosize);

document.querySelectorAll(".examples button").forEach((b) =>
  b.addEventListener("click", () => ask(b.dataset.q)));

$("#clear").addEventListener("click", () => {
  history = [];
  localStorage.removeItem(STORE);
  location.reload();
});

$("#toggle-contents").addEventListener("click", () => $("#contents").classList.toggle("open"));

// ------------------------------------------------------------ sidebar

async function loadOutline() {
  try {
    const r = await fetch("/api/outline");
    if (!r.ok) return;
    const { items } = await r.json();
    for (const it of items) {
      const list = it.type === "table" ? $("#toc-tables") : $("#toc-figures");
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      const num = it.label.split(" ")[1];
      const caption = it.caption.replace(/^(Table|Figure)\s+\S+\.\s*/, "");
      btn.innerHTML = `<span class="num">${num}</span><span>${escapeHtml(caption)}</span>`;
      btn.title = `Page ${it.page} · ${it.section}`;
      btn.addEventListener("click", () => {
        showEvidence([{ ...it, excerpt: it.caption }]);
        input.value = `What does ${it.label} show?`;
        input.focus();
        autosize();
        $("#contents").classList.remove("open");
      });
      li.appendChild(btn);
      list.appendChild(li);
    }
  } catch { /* sidebar is optional */ }
}

async function loadHealth() {
  const el = $("#health");
  try {
    const r = await fetch("/health");
    const h = await r.json();
    if (h.status === "ok") {
      el.className = "ok";
      el.textContent = `${h.index.chunks} passages indexed · ${h.llm.provider}`;
    } else {
      el.className = "bad";
      el.textContent = h.index.error || h.llm.error || "not ready";
      el.title = el.textContent;
    }
  } catch {
    el.className = "bad";
    el.textContent = "server unreachable";
  }
}

// restore the previous conversation
for (const h of history) addEntry({ question: h.question, result: h.result });
if (history.length) showEvidence(history[history.length - 1].result.evidence);

loadOutline();
loadHealth();
