# InterviewSathi 🎙️

**Practice interviews out loud — in English or Hindi. Free, private, on your own device.**

InterviewSathi is a voice-first interview practice app built for engineering
students in tier-2/tier-3 India. Most students prepare for interviews by
reading, but interviews are *spoken*. InterviewSathi lets you answer real
interview questions out loud, and gives you instant, honest feedback on how
you sounded.

## What it does

- 🎤 **Speak your answer** — the browser's built-in speech recognition turns
  your voice into text (English or Hindi). No microphone? Type instead.
- ⏱️ **Pace feedback** — words per minute, with guidance when you rush or drag.
- 🧹 **Filler-word detection** — *um, uh, like, basically, matlab, toh…*
  counted and highlighted right in your answer.
- 🎯 **Relevance score** — checks your answer against what the question
  actually asked.
- 🧭 **Clarity & structure** — flags rambling sentences, repetition and missing
  signposts (*first, for example, as a result…*).
- 💪 **Model points** — after every attempt, see what a strong answer covers.
- 📈 **Progress tracking** — every attempt is stored locally so you can watch
  yourself improve.

## Run it

With Docker (the only dependency is Docker itself):

```bash
docker compose up --build
# open http://localhost:5000  (use Chrome for microphone support)
```

Or with plain Python:

```bash
pip install -r requirements.txt
python app.py
# open http://localhost:5000
```

No API keys. No accounts. No internet needed after install.

## How it works

| Layer | Choice | Why |
| --- | --- | --- |
| Speech-to-text | Browser Web Speech API | Free, private, works in Hindi + English, no keys |
| Feedback engine | Transparent rule-based analysis (Flask) | Instant, explainable, zero cost |
| Storage | Local SQLite file | No cloud, no signup, student owns their data |
| Packaging | Docker / docker-compose | Runs identically anywhere |

Your voice is converted to text **in your browser**. Only the text is analysed,
locally, by the app itself. Nothing is uploaded anywhere.

## Screenshots

| Home | Practice | Feedback |
| --- | --- | --- |
| ![home](docs/screenshot-home.png) | ![practice](docs/screenshot-practice.png) | ![feedback](docs/screenshot-feedback.png) |

## Roadmap

- Company-specific question packs (TCS, Infosys, Wipro drives)
- Optional AI-written answer suggestions (opt-in, user-provided key)
- Shareable weekly practice report for placement cells

## Author

Built by **Ishwari Hase** for the Scaler competition (Round 2).
