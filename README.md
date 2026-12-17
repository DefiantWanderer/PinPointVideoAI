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
2. The model chooses one of four functions: accuracy, worst shots, best shots or strikes. If it chooses none, the app returns a fixed "I only coach from your shots" reply.
3. Python runs the function on `data/shots.json` and does all the maths, including left/right directions.
4. The model receives those results as short sentences and writes the explanation and tip.
5. The backend returns the answer plus the matching shots and their clips. **Videos, and their filenames, are never sent to the model.**

A question takes two model calls and about 1,250 to 1,650 tokens in total (measured with `qwen2.5`). On Groq, check the request and token limits for your account at [console.groq.com/settings/limits](https://console.groq.com/settings/limits); each question uses two requests.

## Setup instructions

1. Clone the repo and enter it:
   ```sh
   git clone https://github.com/<your-username>/<your-repo>.git
   cd <your-repo>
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

To check the analysis functions without any model, run `python test_shots.py`. To add your own clips, see [static/videos/README.md](static/videos/README.md) (only add clips that show you and nobody else).

## Usage examples

Real output from the app, running `qwen2.5` on Ollama against the included sample data. Wording varies between runs.

**Q: Show me my worst shots**

> Based on your worst shots, you are consistently missing to the right at the entry point. The ball is laying down and crossing the arrows to the right, but the issue is most pronounced at the entry where the ball is veering right of the target.
>
> Tip: Try bringing the ball further left at the entry to correct the rightward lean.

*Shown with the clips and measurements for shots 26, 27 and 1.*

**Q: How accurate am I?**

> Your accuracy is good, but the entry point is the least consistent.
>
> Tip: Practise hitting the same board at the entry on every shot.

**Q: What's the weather tomorrow?**

> Sorry, I can only coach from your recorded bowling shots. Try something like "How accurate am I?", "Show me my worst shots" or "Show me my strikes".

## Known limitations

- **The wording can still be wrong.** Python computes the numbers, but a small model writes the prose and can overgeneralise. In the first example above, shot 1 actually laid down 2.5 boards *left*, which "laying down ... to the right" glosses over. The measurements on each video card come straight from the data and are the source of truth.
- **It only answers four kinds of question, one at a time.** There is no chat history, and a question needing two functions ("compare my strikes to my worst shots") gets only one. A bowling question the model fails to match to a function receives the off-topic reply.
- **Left/right assumes a right-handed bowler** (board numbers increase to the left). Directions would be reversed for a left-hander.
- **The AI never watches the video.** It cannot comment on footwork, release or body position, and does not know about lane oil or which pins were left standing.
- **"Best" and "worst" are a simple sum** of the misses at the three points, weighted equally, and include spare attempts as well as first balls.
- **The sample data is fictional** and no video clips are included.

## Future improvements

- Support left-handed bowlers with a handedness setting.
- Import shot data and clips directly from a shot-tracking app instead of editing JSON.
- Track progress over sessions ("Am I more accurate than last month?").
- Rank strike-ball and spare attempts separately.
- Allow follow-up questions and questions that combine several functions.
- Add an evaluation set that checks the model's answers against the data automatically.
