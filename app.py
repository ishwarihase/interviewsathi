#!/usr/bin/env python3
"""
InterviewSathi - voice-first interview practice for tier-2/3 engineering students.

Fully local MVP: no API keys, no external services.
- Flask serves the single-page app and a small JSON API.
- The browser's built-in speech recognition (Web Speech API) turns speech into
  text in English or Hindi, so no speech service or key is needed.
- All feedback (pace, filler words, relevance, clarity, structure) is computed
  here with transparent, rule-based analysis.
- Attempts are stored in a local SQLite file so students can see progress.
"""
import os
import re
import sqlite3
from datetime import datetime

from flask import Flask, jsonify, request

BASE = os.path.dirname(os.path.abspath(__file__))
DB_DIR = (
    os.path.join("/tmp", "interviewsathi-data")
    if os.environ.get("VERCEL")
    else os.path.join(BASE, "data")
)
DB = os.path.join(DB_DIR, "history.db")

app = Flask(__name__, static_folder="static", static_url_path="")

# ---------------------------------------------------------------------------
# Question bank: HR, technical and situational questions freshers actually get.
# `keywords` power the relevance score; `strong_points` are shown after each
# attempt so a student can compare against what a good answer covers.
# ---------------------------------------------------------------------------
QUESTIONS = [
    {
        "id": "hr-intro",
        "category": "HR",
        "text": "Tell me about yourself.",
        "hint": "Present -> past -> future: who you are, your education, one project you are proud of, and why you want this role.",
        "keywords": ["name", "college", "engineering", "project", "skill", "python", "learn", "intern", "goal", "role"],
        "strong_points": [
            "Your name, college and branch in one line",
            "One or two real strengths with an example",
            "A project: what it does and what YOU built",
            "Why this role/company, in one honest line",
        ],
    },
    {
        "id": "hr-strength",
        "category": "HR",
        "text": "What is your biggest strength?",
        "hint": "Name one strength, then prove it with a short real example.",
        "keywords": ["strength", "example", "project", "team", "learn", "problem", "time", "because"],
        "strong_points": [
            "One clear strength, not a list",
            "A specific example from college or a project",
            "How that strength helps this job",
        ],
    },
    {
        "id": "hr-weakness",
        "category": "HR",
        "text": "What is your weakness?",
        "hint": "Pick a real but fixable weakness, and spend most of the answer on what you are doing about it.",
        "keywords": ["weakness", "improve", "working", "better", "practice", "learn", "feedback", "now"],
        "strong_points": [
            "A genuine weakness (not 'I work too hard')",
            "Concrete steps you are taking to fix it",
            "Evidence that the steps are working",
        ],
    },
    {
        "id": "hr-why-company",
        "category": "HR",
        "text": "Why do you want to join our company?",
        "hint": "Connect something specific about the company to your own skills and goals.",
        "keywords": ["company", "product", "learn", "grow", "skill", "team", "technology", "contribute", "career"],
        "strong_points": [
            "One specific fact about the company (product, work, culture)",
            "How your skills match their work",
            "What you want to learn and contribute",
        ],
    },
    {
        "id": "hr-five-years",
        "category": "HR",
        "text": "Where do you see yourself in five years?",
        "hint": "Show ambition tied to skill growth, not a job title alone.",
        "keywords": ["learn", "grow", "skill", "senior", "lead", "team", "expert", "technology", "responsibility"],
        "strong_points": [
            "Skills you want to master",
            "Growing responsibility in the same field",
            "Realistic and honest tone",
        ],
    },
    {
        "id": "hr-pressure",
        "category": "HR",
        "text": "How do you handle pressure or a tight deadline?",
        "hint": "Use a real story: situation, what you did, and the result.",
        "keywords": ["deadline", "plan", "priority", "calm", "break", "task", "team", "result", "time"],
        "strong_points": [
            "A real situation (exam, project deadline, event)",
            "Your method: break down, prioritise, ask for help",
            "The result and what you learned",
        ],
    },
    {
        "id": "tech-project",
        "category": "Technical",
        "text": "Explain your final-year or favourite project.",
        "hint": "Problem -> your solution -> tech stack -> your exact contribution -> result.",
        "keywords": ["project", "problem", "python", "database", "user", "model", "data", "feature", "test", "result"],
        "strong_points": [
            "The problem in one simple line",
            "Tech stack and why you chose it",
            "YOUR part, if it was a team project",
            "One challenge you solved and the outcome",
        ],
    },
    {
        "id": "tech-python",
        "category": "Technical",
        "text": "Why is Python popular for data and AI work? Where would you not use it?",
        "hint": "Cover ecosystem and readability; be honest about speed and mobile.",
        "keywords": ["library", "numpy", "pandas", "easy", "read", "community", "slow", "mobile", "machine", "learning"],
        "strong_points": [
            "Libraries: NumPy, pandas, scikit-learn",
            "Readable, fast to write, big community",
            "Honest limits: raw speed, mobile apps",
        ],
    },
    {
        "id": "tech-db",
        "category": "Technical",
        "text": "What is the difference between SQL and NoSQL databases?",
        "hint": "Structure, scaling and one use case for each.",
        "keywords": ["table", "schema", "document", "scale", "relation", "mongodb", "mysql", "data", "query", "flexible"],
        "strong_points": [
            "SQL: tables, fixed schema, joins",
            "NoSQL: documents/key-value, flexible schema",
            "One use case where each wins",
        ],
    },
    {
        "id": "sit-team-conflict",
        "category": "Situational",
        "text": "Tell me about a time you disagreed with a teammate.",
        "hint": "Show listening and a fair resolution, not winning the argument.",
        "keywords": ["team", "listen", "understand", "point", "discuss", "decide", "result", "project", "both"],
        "strong_points": [
            "The disagreement in one line",
            "How you listened and discussed",
            "The decision and the project result",
        ],
    },
    {
        "id": "sit-failure",
        "category": "Situational",
        "text": "Tell me about a time you failed.",
        "hint": "Own the failure, then focus on the lesson and what changed.",
        "keywords": ["fail", "mistake", "learn", "realize", "change", "next", "improve", "because"],
        "strong_points": [
            "A real failure, owned honestly",
            "What you learned from it",
            "What you do differently now",
        ],
    },
    {
        "id": "sit-learn-fast",
        "category": "Situational",
        "text": "Tell me about a time you had to learn something new quickly.",
        "hint": "Show your learning method: resources, practice, feedback.",
        "keywords": ["learn", "new", "tutorial", "practice", "documentation", "project", "days", "build", "ask"],
        "strong_points": [
            "What you had to learn and why",
            "Your method (docs, tutorials, building)",
            "Proof it worked (what you shipped)",
        ],
    },
]

# ---------------------------------------------------------------------------
# Filler words: English plus common Hindi/Hinglish hesitation fillers.
# Multi-word fillers are counted first so "you know" is not double counted.
# ---------------------------------------------------------------------------
FILLERS_MULTI = ["you know", "i mean", "kind of", "sort of", "you see", "kya kehte hain", "hai na"]
FILLERS_SINGLE = [
    "um", "uh", "er", "erm", "ah", "hmm", "like", "basically", "actually",
    "literally", "seriously", "right", "okay", "so", "well",
    "matlab", "toh", "yaar", "achha", "accha", "aise", "wohi", "bola",
]

STRUCTURE_MARKERS = [
    "first", "firstly", "then", "after that", "next", "finally", "lastly",
    "because", "so that", "as a result", "for example", "for instance",
    "in my project", "my role", "i learned", "i learnt", "the result was",
]

WORD_RE = re.compile(r"[a-zA-Z']+")


def get_db():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE IF NOT EXISTS attempts (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               question_id TEXT NOT NULL,
               transcript TEXT NOT NULL,
               duration REAL,
               wpm REAL,
               filler_count INTEGER,
               overall INTEGER,
               scores TEXT,
               created_at TEXT NOT NULL
           )"""
    )
    return conn


def find_question(qid):
    for q in QUESTIONS:
        if q["id"] == qid:
            return q
    return None


def count_fillers(text_lower):
    """Return (total_filler_count, list of matched filler phrases)."""
    hits = []
    remaining = " " + text_lower + " "
    for phrase in FILLERS_MULTI:
        pat = re.compile(r"\b" + re.escape(phrase) + r"\b")
        found = pat.findall(remaining)
        hits.extend([phrase] * len(found))
        remaining = pat.sub(" ", remaining)
    for w in FILLERS_SINGLE:
        pat = re.compile(r"\b" + re.escape(w) + r"\b")
        found = pat.findall(remaining)
        hits.extend([w] * len(found))
        remaining = pat.sub(" ", remaining)
    return len(hits), hits


def stem_match(keyword, words):
    """Loose match: a keyword counts if any word starts with its 5-letter stem."""
    stem = keyword[:5].lower()
    return any(w.startswith(stem) or stem in w for w in words)


def score_band(value, ideal_lo, ideal_hi, ok_lo, ok_hi):
    if ideal_lo <= value <= ideal_hi:
        return 100
    if ok_lo <= value <= ok_hi:
        return 70
    return 35


def analyze(transcript, duration, pauses, question):
    words = WORD_RE.findall(transcript.lower())
    n = len(words)
    feedback = []  # list of {area, message}

    # --- pace ---------------------------------------------------------------
    wpm = None
    if duration and duration > 0:
        wpm = round(n / (duration / 60.0))
        pace_score = score_band(wpm, 110, 160, 85, 190)
        if wpm < 85:
            feedback.append({"area": "Pace", "message": f"You spoke at about {wpm} words per minute, which feels slow. Aim for 110-160. Try to keep energy up and avoid trailing off."})
        elif wpm > 190:
            feedback.append({"area": "Pace", "message": f"You spoke at about {wpm} words per minute, which is very fast. Slow down to 110-160 so the interviewer can follow you."})
        else:
            feedback.append({"area": "Pace", "message": f"Good pace: about {wpm} words per minute."})
    else:
        pace_score = 60

    long_pauses = [p for p in (pauses or []) if p >= 2.5]
    if len(long_pauses) >= 3:
        feedback.append({"area": "Pace", "message": f"There were {len(long_pauses)} long silences (2.5s+). It is fine to pause and think, but say a small bridge like 'let me think for a second' instead of going quiet."})

    # --- fillers ------------------------------------------------------------
    filler_count, filler_hits = count_fillers(transcript.lower())
    per_100 = (filler_count / n * 100.0) if n else 0
    if per_100 <= 2:
        filler_score = 100
        feedback.append({"area": "Filler words", "message": f"Only {filler_count} filler word(s). Clean speech."})
    elif per_100 <= 5:
        filler_score = 70
        feedback.append({"area": "Filler words", "message": f"You used {filler_count} filler words ({per_100:.1f} per 100 words), like '{', '.join(sorted(set(filler_hits))[:3])}'. Pause silently instead of filling the gap."})
    else:
        filler_score = 35
        feedback.append({"area": "Filler words", "message": f"High filler use: {filler_count} fillers ({per_100:.1f} per 100 words). Practice answering the same question 3 times and notice each filler."})

    # --- relevance ----------------------------------------------------------
    if n >= 8:
        covered = [k for k in question["keywords"] if stem_match(k, words)]
        rel_ratio = len(covered) / max(len(question["keywords"]), 1)
        relevance_score = min(100, round(rel_ratio * 130))  # covering ~75% of keywords = 100
        if relevance_score < 50:
            feedback.append({"area": "Relevance", "message": "Your answer drifted from the question. Re-read the question, pick 2-3 points that directly answer it, and start with those."})
        elif relevance_score < 80:
            feedback.append({"area": "Relevance", "message": "You partly answered the question. Add one more point that directly addresses what was asked."})
        else:
            feedback.append({"area": "Relevance", "message": "Your answer stayed on the question. Good."})
    else:
        covered = []
        relevance_score = 30
        feedback.append({"area": "Relevance", "message": "The answer was very short, so it is hard to judge relevance. Aim for a 45-90 second answer with at least two concrete points."})

    # --- clarity ------------------------------------------------------------
    sentences = [s for s in re.split(r"[.!?]+", transcript) if s.strip()]
    avg_sent = (n / len(sentences)) if sentences else n
    uniq_ratio = (len(set(words)) / n) if n else 0
    clarity = 100
    if n < 25:
        clarity -= 35
        feedback.append({"area": "Clarity", "message": "Too short to show your thinking. Use the hint and say more, with one example."})
    if avg_sent > 28:
        clarity -= 30
        feedback.append({"area": "Clarity", "message": "Your sentences ran very long. Use shorter sentences; one idea per sentence."})
    if uniq_ratio < 0.38 and n >= 25:
        clarity -= 25
        feedback.append({"area": "Clarity", "message": "You repeated the same words often. Try synonyms and avoid saying the same phrase again."})
    clarity = max(20, clarity)

    # --- structure ----------------------------------------------------------
    t = " " + transcript.lower() + " "
    markers = [m for m in STRUCTURE_MARKERS if (" " + m + " ") in t or t.startswith(m + " ")]
    structure_score = min(100, 30 + 35 * len(markers))
    if len(markers) == 0:
        feedback.append({"area": "Structure", "message": "Your answer had no clear signposts. Use words like 'first', 'for example', 'as a result' so the listener can follow your story."})
    elif len(markers) >= 2:
        feedback.append({"area": "Structure", "message": "Nice structure; your answer had clear signposts."})

    # --- overall ------------------------------------------------------------
    overall = round(
        0.30 * relevance_score
        + 0.20 * pace_score
        + 0.20 * filler_score
        + 0.15 * clarity
        + 0.15 * structure_score
    )

    return {
        "overall": overall,
        "word_count": n,
        "wpm": wpm,
        "filler_count": filler_count,
        "fillers": sorted(set(filler_hits)),
        "long_pauses": len(long_pauses),
        "covered_keywords": covered,
        "scores": {
            "pace": pace_score,
            "fillers": filler_score,
            "relevance": relevance_score,
            "clarity": clarity,
            "structure": structure_score,
        },
        "feedback": feedback,
    }


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------
@app.route("/api/questions")
def api_questions():
    return jsonify([
        {"id": q["id"], "category": q["category"], "text": q["text"],
         "hint": q["hint"], "strong_points": q["strong_points"]}
        for q in QUESTIONS
    ])


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    data = request.get_json(force=True)
    question = find_question(data.get("question_id", ""))
    transcript = (data.get("transcript") or "").strip()
    if not question:
        return jsonify({"error": "unknown question"}), 400
    if not transcript:
        return jsonify({"error": "empty transcript"}), 400
    duration = data.get("duration_seconds") or 0
    pauses = data.get("pauses") or []
    result = analyze(transcript, duration, pauses, question)

    conn = get_db()
    cur = conn.execute(
        "INSERT INTO attempts (question_id, transcript, duration, wpm, filler_count, overall, scores, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (question["id"], transcript, duration, result["wpm"], result["filler_count"],
         result["overall"], json_dump(result["scores"]), datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    result["attempt_id"] = cur.lastrowid
    conn.close()
    result["question"] = {"id": question["id"], "text": question["text"],
                          "strong_points": question["strong_points"]}
    return jsonify(result)


@app.route("/api/history")
def api_history():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, question_id, wpm, filler_count, overall, scores, created_at FROM attempts ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()
    out = []
    for r in rows:
        q = find_question(r["question_id"])
        out.append({
            "id": r["id"], "question": q["text"] if q else r["question_id"],
            "category": q["category"] if q else "?",
            "wpm": r["wpm"], "fillers": r["filler_count"],
            "overall": r["overall"], "when": r["created_at"],
        })
    return jsonify(out)


def json_dump(o):
    import json
    return json.dumps(o)


@app.route("/")
def index():
    return app.send_static_file("index.html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
