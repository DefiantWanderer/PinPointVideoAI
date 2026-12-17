# Bowling Coach AI

A web app for **beginner bowlers who record their shots and want to know what the numbers mean**. Type a question such as "What went wrong on my worst shots?" and get a short, plain-language coaching answer based on your own shot data, with the matching video clips beside it.

Capstone project for the DigiPen *AI Application Development 2026* course.

## Problem statement

Shot-tracking apps record which board the ball landed on, crossed at the arrows and entered the pins on. A beginner looking at that table usually can't tell what matters, which shots are worth rewatching, or what to practise next. This app lets them ask in their own words, finds the relevant shots, explains them with one concrete tip, and puts the right clips in front of them.

## Technology stack

- **Python 3.10+** and **Flask** for the backend
- **Qwen** as the language model, on either:
  - **Ollama** (default): `qwen2.5` running locally, free, no API key, no token limits
  - **Groq** (optional): `qwen/qwen3.8-27b` hosted, free tier, needs an API key
- **openai** Python SDK, which talks to both through their OpenAI-compatible APIs
- **python-dotenv** for configuration; plain HTML, CSS and JavaScript for the page

How a question is answered:

1. The browser sends the question to the Flask backend.
2. The model chooses one of six functions: accuracy, worst shots, best shots, strikes, spares or stats. If it chooses none, the app returns a fixed "I only coach from your shots" reply.
3. Python runs the function on `data/shots.json` and does all the maths, including left/right directions.
4. The model receives those results as short sentences and writes the explanation and tip.
5. The backend returns the answer plus the matching shots and their clips. **Videos, and their filenames, are never sent to the model.**

A question takes two model calls and about 1,250 to 1,650 tokens in total (measured with `qwen2.5`). On Groq, check the request and token limits for your account at [console.groq.com/settings/limits](https://console.groq.com/settings/limits); each question uses two requests.

## Setup instructions

1. Clone the repo and enter it:
   ```sh
   git clone https://github.com/DefiantWanderer/PinPointVideo.git
   cd PinPointVideo
   ```
2. Create and activate a virtual environment:
   ```sh
   python -m venv venv
   # Windows (PowerShell)
   venv\Scripts\Activate.ps1
   # macOS / Linux
   source venv/bin/activate
   ```
3. Install the dependencies:
   ```sh
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` (`copy` on Windows, `cp` on macOS/Linux), then choose a model:
   - **Ollama (no key):** install [Ollama](https://ollama.com), run `ollama pull qwen2.5`, and leave `LLM_PROVIDER=ollama`.
   - **Groq:** set `LLM_PROVIDER=groq` and put your key from [console.groq.com/keys](https://console.groq.com/keys) in `GROQ_API_KEY`. The key stays on the backend and is never sent to the browser.
5. Run the app and open http://127.0.0.1:5000:
   ```sh
   python app.py
   ```

To check the analysis functions without any model, run `python test_shots.py`. The repo includes 38 recorded shots and their clips. To use your own data and clips, see [static/videos/README.md](static/videos/README.md).

## Usage examples

Real output from the app, running `qwen2.5` on Ollama against the included shot data. Wording varies between runs.

**Q: Show me my worst shots**

> Your worst shots tend to miss to the left at the laydown point. The arrows and entry points also show a leftward lean.
>
> Tip: Try bringing the ball slightly further to the right at the laydown point.

*Shown with the clips and measurements for the three shots furthest from their targets.*

**Q: How accurate am I?**

> Your accuracy shows a tendency to miss shots to the left. The laydown is the least consistent measuring point.
>
> Tip: Practise hitting the same board at the laydown on every shot.

**Q: What's the weather tomorrow?**

> Sorry, I can only coach from your recorded bowling shots. Try something like "How accurate am I?", "Show me my worst shots" or "Show me my strikes".

## Known limitations

- **The wording can still be wrong.** Python computes the numbers, but a small model writes the prose and can overgeneralise or add claims the data does not support, such as saying a shot hit the pocket. The measurements on each video card come straight from the data and are the source of truth.
- **It only answers six kinds of question, one at a time.** There is no chat history, and a question needing two functions ("compare my strikes to my worst shots") gets only one. A bowling question the model fails to match to a function receives the off-topic reply.
- **Left/right assumes a right-handed bowler** (board numbers increase to the left). Directions would be reversed for a left-hander.
- **The AI never watches the video.** It cannot comment on footwork, release or body position, and does not know about lane oil or which pins were left standing.
- **"Best" and "worst" are a simple sum** of the misses at the three points, weighted equally. Worst shots only considers first balls (10 pins standing); best shots also includes spare attempts.
- **The dataset is small and partly incomplete**: 38 shots from one bowler, 6 of them recorded without targets. Those 6 are left out of accuracy and best/worst.
- **Spare attempts are measured against whatever target was recorded**, which in this data is often the strike line, so their misses are not very meaningful.

## Future improvements

- Support left-handed bowlers with a handedness setting.
- Import shot data and clips directly from a shot-tracking app instead of editing JSON.
- Track progress over sessions ("Am I more accurate than last month?").
- Rank strike-ball and spare attempts separately.
- Allow follow-up questions and questions that combine several functions.
- Add an evaluation set that checks the model's answers against the data automatically.
