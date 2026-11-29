/* InterviewSathi frontend.
   Voice capture uses the browser's built-in Web Speech API (no keys, no server
   upload). The transcript is sent to the local Flask API for analysis only. */

const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let questions = [];
let currentQ = null;
let recog = null;
let recording = false;
let startTs = 0;
let pauses = [];          // gaps (seconds) between final speech segments
let lastFinalTs = 0;
let timerInt = null;

const $ = (id) => document.getElementById(id);

function show(name) {
  document.querySelectorAll(".screen").forEach((s) => s.classList.add("hidden"));
  $("screen-" + name).classList.remove("hidden");
  window.scrollTo(0, 0);
}

document.querySelectorAll(".back").forEach((b) =>
  b.addEventListener("click", () => show(b.dataset.go))
);

/* ---------------- home: question list ---------------- */
async function loadQuestions() {
  questions = await (await fetch("/api/questions")).json();
  renderQuestions("All");
}

function renderQuestions(cat) {
  const list = $("question-list");
  list.innerHTML = "";
  questions
    .filter((q) => cat === "All" || q.category === cat)
    .forEach((q) => {
      const card = document.createElement("div");
      card.className = "qcard";
      card.innerHTML =
        `<div class="qcat">${q.category}</div>` +
        `<div class="qtext">${q.text}</div>` +
        `<button class="primary practice">Practice</button>`;
      card.querySelector(".practice").addEventListener("click", () => openPractice(q));
      list.appendChild(card);
    });
}

document.querySelectorAll("#cat-chips .chip").forEach((c) =>
  c.addEventListener("click", () => {
    document.querySelectorAll("#cat-chips .chip").forEach((x) => x.classList.remove("active"));
    c.classList.add("active");
    renderQuestions(c.dataset.cat);
  })
);

/* ---------------- practice: record ---------------- */
function openPractice(q) {
  currentQ = q;
  $("p-cat").textContent = q.category;
  $("p-text").textContent = q.text;
  $("p-hint").textContent = q.hint;
  $("transcript").value = "";
  $("btn-feedback").disabled = true;
  $("rec-timer").textContent = "0:00";
  pauses = [];
  if (!SR) $("no-mic").classList.remove("hidden");
  show("practice");
}

function fmtTime(s) {
  return Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");
}

function startRec() {
  if (!SR) return;
  recog = new SR();
  recog.lang = $("lang").value;
  recog.continuous = true;
  recog.interimResults = true;

  recog.onresult = (e) => {
    let interim = "";
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const res = e.results[i];
      if (res.isFinal) {
        const now = (Date.now() - startTs) / 1000;
        if (lastFinalTs > 0) {
          const gap = now - lastFinalTs;
          if (gap > 1.5) pauses.push(gap);
        }
        lastFinalTs = now;
        const ta = $("transcript");
        ta.value = (ta.value + " " + res[0].transcript.trim()).trim() + " ";
      } else {
        interim += res[0].transcript;
      }
    }
    $("rec-status").textContent = interim ? "Listening: " + interim : "Listening...";
  };

  recog.onerror = (e) => {
    if (e.error === "not-allowed" || e.error === "service-not-allowed") {
      $("no-mic").classList.remove("hidden");
      $("rec-status").textContent = "Microphone blocked - type your answer below instead.";
    }
    stopRec();
  };
  recog.onend = () => { if (recording) recog.start(); };  // auto-restart while active

  recording = true;
  startTs = Date.now();
  lastFinalTs = 0;
  $("btn-mic").classList.add("recording");
  $("rec-status").textContent = "Listening...";
  timerInt = setInterval(() => {
    $("rec-timer").textContent = fmtTime((Date.now() - startTs) / 1000);
  }, 500);
  try { recog.start(); } catch (e) { /* already started */ }
}

function stopRec() {
  recording = false;
  clearInterval(timerInt);
  $("btn-mic").classList.remove("recording");
  $("rec-status").textContent = "Stopped. You can edit the text, then tap Get feedback.";
  if (recog) { try { recog.stop(); } catch (e) {} }
  $("btn-feedback").disabled = $("transcript").value.trim().length < 3;
}

$("btn-mic").addEventListener("click", () => (recording ? stopRec() : startRec()));
$("transcript").addEventListener("input", () => {
  $("btn-feedback").disabled = $("transcript").value.trim().length < 3;
});
$("btn-clear").addEventListener("click", () => {
  $("transcript").value = "";
  pauses = [];
  startTs = Date.now();
  lastFinalTs = 0;
  $("btn-feedback").disabled = true;
  $("rec-status").textContent = "Cleared. Speak or type again.";
});

/* ---------------- feedback ---------------- */
function esc(s) {
  return s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function highlightFillers(text, fillers) {
  let html = esc(text);
  fillers.forEach((f) => {
    const re = new RegExp("\\b(" + f.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/ /g, "\\s+") + ")\\b", "gi");
    html = html.replace(re, "<mark>$1</mark>");
  });
  return html;
}

function bandClass(v) { return v >= 70 ? "" : v >= 45 ? "mid" : "low"; }

$("btn-feedback").addEventListener("click", async () => {
  stopRec();
  const duration = startTs ? (Date.now() - startTs) / 1000 : 0;
  const body = {
    question_id: currentQ.id,
    transcript: $("transcript").value.trim(),
    duration_seconds: Math.round(duration),
    pauses: pauses.map((p) => Math.round(p * 10) / 10),
  };
  $("btn-feedback").disabled = true;
  $("btn-feedback").textContent = "Analysing...";
  const res = await fetch("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  $("btn-feedback").textContent = "Get feedback";
  $("btn-feedback").disabled = false;
  if (!res.ok) return;
  renderFeedback(await res.json());
});

function renderFeedback(r) {
  $("f-question").textContent = r.question.text;
  const ring = document.querySelector(".ring");
  ring.className = "ring " + bandClass(r.overall);
  $("f-overall").textContent = r.overall;

  const s = r.scores;
  const m = [
    [r.wpm ? r.wpm + " wpm" : "-", "speaking pace"],
    [r.filler_count, "filler words"],
    [s.relevance + "/100", "relevance"],
    [s.clarity + "/100", "clarity"],
    [s.structure + "/100", "structure"],
  ];
  $("f-metrics").innerHTML = m
    .map(([v, l]) => `<div class="metric"><div class="mv">${v}</div><div class="ml">${l}</div></div>`)
    .join("");

  $("f-transcript").innerHTML = highlightFillers($("transcript").value.trim(), r.fillers);
  $("f-feedback").innerHTML = r.feedback
    .map((f) => `<li><b>${esc(f.area)}:</b> ${esc(f.message)}</li>`)
    .join("");
  $("f-strong").innerHTML = r.question.strong_points.map((p) => `<li>${esc(p)}</li>`).join("");
  show("feedback");
}

$("btn-retry").addEventListener("click", () => openPractice(currentQ));
$("btn-nextq").addEventListener("click", () => {
  const i = questions.findIndex((q) => q.id === currentQ.id);
  openPractice(questions[(i + 1) % questions.length]);
});

/* ---------------- progress ---------------- */
$("btn-progress").addEventListener("click", async () => {
  const rows = await (await fetch("/api/history")).json();
  const stats = $("prog-stats");
  const list = $("prog-list");
  if (!rows.length) {
    stats.innerHTML = "No practice attempts yet. Pick a question and speak!";
    list.innerHTML = "";
  } else {
    const avg = Math.round(rows.reduce((a, r) => a + r.overall, 0) / rows.length);
    const best = Math.max(...rows.map((r) => r.overall));
    stats.innerHTML =
      `<span>Attempts: <b>${rows.length}</b></span>` +
      `<span>Average score: <b>${avg}</b></span>` +
      `<span>Best score: <b>${best}</b></span>`;
    list.innerHTML = "";
    rows.forEach((r) => {
      const item = document.createElement("div");
      item.className = "pitem";
      item.innerHTML =
        `<div class="pmeta"><div class="pq">${esc(r.question)}</div>` +
        `<div class="pw">${r.category} · ${r.when.replace("T", " ")}${r.wpm ? " · " + r.wpm + " wpm" : ""} · ${r.fillers} fillers</div></div>` +
        `<div style="width:90px"><div class="pbar ${bandClass(r.overall)}" style="width:${r.overall}%"></div></div>` +
        `<b>${r.overall}</b>`;
      list.appendChild(item);
    });
  }
  show("progress");
});


/* ---------------- deep links (shareable screens) ---------------- */
async function handleHash() {
  const h = location.hash;
  if (h.startsWith("#q=")) {
    const q = questions.find((x) => x.id === h.slice(3));
    if (q) openPractice(q);
  } else if (h === "#progress") {
    $("btn-progress").click();
  } else if (h === "#demo-fill") {
    const q = questions.find((x) => x.id === "hr-intro");
    openPractice(q);
    $("transcript").value = "Um, my name is Priya and, uh, I am in final year of engineering at a college in Nashik. I like python because it is easy to read. In my project, I built a small attendance app with a database, and my role was the backend. First I designed the tables, then I wrote the code, and as a result our teachers could mark attendance faster.";
    $("rec-status").textContent = "Stopped. You can edit the text, then tap Get feedback.";
    $("rec-timer").textContent = "0:42";
    $("btn-feedback").disabled = false;
  } else if (h === "#demo") {
    const q = questions.find((x) => x.id === "hr-intro");
    openPractice(q);
    $("transcript").value = "Um, my name is Priya and, uh, I am in final year of engineering at a college in Nashik. I like python because it is easy to read. In my project, I built a small attendance app with a database, and my role was the backend. First I designed the tables, then I wrote the code, and as a result our teachers could mark attendance faster. I want to learn more skills and grow in this role.";
    startTs = Date.now() - 42000; pauses = [3.1, 2.8];
    $("btn-feedback").disabled = false;
    $("btn-feedback").click();
  }
}
loadQuestions().then(handleHash);
