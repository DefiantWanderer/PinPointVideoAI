"""Flask web server for Bowling Coach AI. Run: python app.py"""

import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request, url_for

import coach
import shots

app = Flask(__name__)
VIDEO_DIR = Path(app.static_folder) / "videos"


# Build what the browser needs for one shot's card, with video_url set to None if the clip file is absent.
def shot_card(shot):
    name = shot["video"]
    exists = bool(name) and Path(name).name == name and (VIDEO_DIR / name).is_file()
    return {
        "id": shot["id"],
        "pins_standing_start": shot["pins_standing_start"],
        "pins_standing_end": shot["pins_standing_end"],
        "ball_speed_mph": shot["ball_speed_mph"],
        "total_miss": shot["total_miss"],
        "misses": {
            point: coach.describe_miss(shot["misses"][point]) if shot["misses"] else "no target recorded"
            for point in shots.POINTS
        },
        "boards": {point: shot[f"{point}_board"] for point in shots.POINTS},
        "targets": {point: shot[f"target_{point}"] for point in shots.POINTS} if shot["misses"] else None,
        "video": name,
        "video_url": url_for("static", filename=f"videos/{name}") if exists else None,
    }


# Serve the single page of the app.
@app.get("/")
def index():
    return render_template("index.html")


# Answer a question as JSON, always returning either an answer with videos or a readable error.
@app.post("/api/ask")
def ask():
    body = request.get_json(silent=True)
    question = body.get("question") if isinstance(body, dict) else None
    if not isinstance(question, str) or not question.strip():
        return jsonify(error="Please type a question about your shots first."), 400
    try:
        result = coach.answer_question(question)
        videos = [shot_card(s) for s in result["shots"]]
        return jsonify(answer=result["answer"], videos=videos, stats=result.get("stats"),
                       breakdown=result["function"] in coach.TABLE_FUNCTIONS)
    except (coach.CoachError, shots.DataError) as e:
        return jsonify(error=str(e)), 200
    except Exception:
        app.logger.exception("Unexpected error while answering a question")
        return jsonify(error="Something went wrong on the server. Details are in the terminal."), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT") or 5000))
