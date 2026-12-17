"""The AI harness: the model picks a shot function, Python runs it, the model explains the result.

Works with Ollama (local) or Groq (hosted), both through their OpenAI-compatible APIs.
The model never receives video filenames or video content.
"""

import json
import os
import re
import sys
from pathlib import Path

import openai
from dotenv import load_dotenv

import shots

SYSTEM_PROMPT = """You are a friendly bowling coach for a beginner.

You have tools that look up the bowler's recorded shots.
- For any question about the bowler's shots, aim, accuracy, misses, strikes, spares, stats or how to improve, call exactly one tool, the one that best fits.
- If the question is not about their bowling, do not call a tool. Politely decline and say you only coach from their shot data.

When you have a tool result, write the answer:
- Answer ONLY from the returned shot data. Never invent or estimate a number, a shot, or a cause that the data does not show.
- Copy numbers and left/right directions exactly as given. Do not do your own arithmetic.
- When describing several shots, use the "Pattern across these shots" lines. Never say shots were "consistently" or "all" off in one direction unless the pattern lines show that. Never mention hook or spin; they are not measured.
- You cannot see any video. Never mention the bowler's body, form, approach or release. You may invite them to watch the clips shown below your answer.
- Base the tip on the "Suggested tip" line if there is one, and never reverse its left/right direction.
- The three measuring points are: laydown (where the ball first lands on the lane), arrows (where it crosses the arrows) and entry (where it reaches the pins). Positions are in boards.
- Use plain language, under 150 words, no tables.
- End with exactly one concrete tip, on its own line, starting with "Tip:"."""

load_dotenv(Path(__file__).resolve().parent / ".env")

PROVIDERS = {
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "default_model": "qwen2.5",
        "extra_body": {},
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "qwen/qwen3.8-27b",
        # Qwen on Groq can emit reasoning tokens; they are not needed here and count against the free tier.
        "extra_body": {"reasoning_effort": "none"},
    },
}

# Functions whose per-shot numbers are shown as tables on the page.
TABLE_FUNCTIONS = {"get_strike_shots", "get_best_shots", "get_worst_shots"}

OFF_TOPIC_MESSAGE = (
    "Sorry, I can only coach from your recorded bowling shots. "
    'Try something like "How accurate am I?", "Show me my worst shots", "Show me my strikes" or "Show me my spares".'
)


# Build the schema for a tool that takes an optional shot count.
def _count_param(description):
    return {
        "type": "object",
        "properties": {"n": {"type": "integer", "description": description}},
    }


TOOLS = [
    {"type": "function", "function": {
        "name": "get_accuracy",
        "description": "Overall accuracy: the smallest, largest and average miss at laydown, arrows and entry, "
                       "over all first-ball shots. Use for consistency, general aim, or what to work on.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "get_worst_shots",
        "description": "The first-ball shots (10 pins standing) that missed their targets by the most. Use for worst, bad or off-target shots.",
        "parameters": _count_param("How many shots to return, 1 to 10. Default 3."),
    }},
    {"type": "function", "function": {
        "name": "get_best_shots",
        "description": "The shots that came closest to their targets. Use for best, good or most accurate shots.",
        "parameters": _count_param("How many shots to return, 1 to 10. Default 3."),
    }},
    {"type": "function", "function": {
        "name": "get_strike_shots",
        "description": "Every strike: all 10 pins knocked down with the first ball. Use for questions about strikes.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "get_spare_shots",
        "description": "Every spare attempt (fewer than 10 pins standing before the shot), and how many were converted. "
                       "Use for questions about spares or picking up remaining pins.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "get_stats",
        "description": "Summary statistics: strike percentage, spare percentage, ball path and average ball speeds. "
                       "Use for questions about stats, statistics, percentages, ball speed or an overall summary.",
        "parameters": {"type": "object", "properties": {}},
    }},
]


class CoachError(Exception):
    """A problem with a message that is safe to show to the user."""


# Create the API client and settings for the provider named in .env, or explain what is misconfigured.
def get_client():
    name = (os.getenv("LLM_PROVIDER") or "ollama").strip().lower()
    if name not in PROVIDERS:
        raise CoachError(f'LLM_PROVIDER is "{name}", but it must be "ollama" or "groq". Check your .env file.')
    provider = PROVIDERS[name]
    api_key = "ollama"  # Ollama ignores the key, but the SDK requires a value.
    if name == "groq":
        api_key = (os.getenv("GROQ_API_KEY") or "").strip()
        if not api_key or api_key == "your_groq_api_key_here":
            raise CoachError("No Groq API key found. Add GROQ_API_KEY to your .env file and restart the app, "
                             "or set LLM_PROVIDER=ollama to run locally without a key.")
    model = (os.getenv("LLM_MODEL") or "").strip() or provider["default_model"]
    client = openai.OpenAI(base_url=provider["base_url"], api_key=api_key, timeout=120, max_retries=1)
    return client, name, model, provider["extra_body"]


# Send one chat request and return the reply message, converting API failures into readable errors.
def ask_model(client, name, model, extra_body, messages, **kwargs):
    try:
        response = client.chat.completions.create(
            model=model, messages=messages, temperature=0.2, max_tokens=400,
            extra_body=extra_body, **kwargs,
        )
    except openai.AuthenticationError:
        raise CoachError("The AI service rejected the API key. Check GROQ_API_KEY in your .env file.")
    except openai.RateLimitError:
        raise CoachError("The AI service's rate limit was reached. Wait a minute and try again "
                         "(if it persists, the daily free limit may be used up).")
    except openai.NotFoundError:
        hint = f' Run "ollama pull {model}" first.' if name == "ollama" else " Check LLM_MODEL in your .env file."
        raise CoachError(f'The model "{model}" was not found.' + hint)
    except openai.APITimeoutError:
        raise CoachError("The AI model took too long to respond. Please try again.")
    except openai.APIConnectionError:
        hint = " Is Ollama running?" if name == "ollama" else " Check your internet connection."
        raise CoachError("Could not connect to the AI service." + hint)
    except openai.OpenAIError as e:
        print(f"AI request failed: {e}", file=sys.stderr)
        raise CoachError("The AI service returned an error. Please try again; details are in the terminal.")
    if not response.choices:
        raise CoachError("The AI service returned an empty response. Please try again.")
    return response.choices[0].message


# Run the shot function the model asked for, clamping the only argument it is allowed to set.
def run_tool(name, raw_arguments):
    if name == "get_accuracy":
        return shots.get_accuracy()
    if name == "get_strike_shots":
        return shots.get_strike_shots()
    if name == "get_spare_shots":
        return shots.get_spare_shots()
    if name == "get_stats":
        return shots.get_stats()
    if name in ("get_worst_shots", "get_best_shots"):
        try:
            n = min(max(int(json.loads(raw_arguments or "{}").get("n", 3)), 1), 10)
        except (ValueError, TypeError, AttributeError, OverflowError):
            n = 3
        return getattr(shots, name)(n)
    raise CoachError("The AI asked for a function that does not exist. Please rephrase your question.")


# Put a signed miss into words so the model never has to interpret the sign (right-handed convention).
def describe_miss(miss):
    if miss == 0:
        return "on target"
    boards = abs(miss)
    return f"{boards:g} {'board' if boards == 1 else 'boards'} {'left' if miss > 0 else 'right'} of target"


# Turn a function result into video-free sentences, with every comparison already worked out for the model.
def data_for_model(name, result):
    labels = {"laydown": "Laydown", "arrow": "Arrows", "entry": "Entry"}
    if name == "get_accuracy":
        lines = [f"Accuracy over {result['shot_count']} first-ball shots."]
        for point, label in labels.items():
            stats = result[point]
            average = ("no consistent lean to the left or right"
                       if abs(stats["avg"]) < 0.5 else f"{describe_miss(stats['avg'])} on average")
            lines.append(f"- {label}: {average}. Individual shots ranged from "
                         f"{describe_miss(stats['min'])} to {describe_miss(stats['max'])}.")
        widest = max(labels, key=lambda p: result[p]["max"] - result[p]["min"])
        lines.append(f"Least consistent measuring point: {labels[widest]}.")
        lines.append(f"Suggested tip: practise hitting the same board at the {labels[widest]} on every shot.")
        return "\n".join(lines)

    if name == "get_spare_shots":
        converted = sum(s["pins_standing_end"] == 0 for s in result)
        lines = [f"The bowler had {len(result)} spare attempts: {converted} converted and {len(result) - converted} missed."]
        rates = {}
        for pins in sorted({s["pins_standing_start"] for s in result}):
            group = [s for s in result if s["pins_standing_start"] == pins]
            made = sum(s["pins_standing_end"] == 0 for s in group)
            rates[pins] = made / len(group)
            lines.append(f"- With {pins} {'pin' if pins == 1 else 'pins'} standing: converted {made} of {len(group)}.")
        hardest = min(rates, key=rates.get)
        if rates[hardest] < 1:
            lines.append(f"Suggested tip: practise spares with {hardest} {'pin' if hardest == 1 else 'pins'} standing, "
                         "which has the lowest conversion rate.")
        return "\n".join(lines)

    if name == "get_stats":
        lines = ["These stats are already displayed to the bowler. Give a one or two sentence summary and a tip."]
        strikes, spares = result["strikes"], result["spares"]
        if strikes["attempts"]:
            lines.append(f"- Strike percentage: {strikes['percentage']:g}% ({strikes['made']} of {strikes['attempts']} first balls). "
                         f"Average first-ball speed: {strikes['avg_speed_mph']} mph.")
        if spares["attempts"]:
            lines.append(f"- Spare percentage: {spares['percentage']:g}% ({spares['made']} of {spares['attempts']} spare attempts). "
                         f"Average spare-ball speed: {spares['avg_speed_mph']} mph.")
        if strikes["attempts"] and spares["attempts"]:
            weaker = "strikes" if strikes["percentage"] < spares["percentage"] else "spares"
            lines.append(f"Suggested tip: {weaker} have the lower percentage, so make that the focus of the next practice session.")
        return "\n".join(lines)

    kinds = {
        "get_worst_shots": "the shots that missed their targets by the most, worst first",
        "get_best_shots": "the shots that came closest to their targets, best first",
        "get_strike_shots": "all of the bowler's strikes",
    }
    lines = [f"These are {kinds[name]} ({len(result)} shown).",
             "The numbers for each shot and the pattern are already displayed to the bowler in tables. "
             "Do not list or repeat them. Write only one or two sentences of summary, then the tip."]
    for s in result:
        if s["misses"] is None:
            misses = "no target was recorded, so misses are unknown."
        else:
            misses = "; ".join(f"{labels[p]} {describe_miss(m)}" for p, m in s["misses"].items())
            misses += "."  # The summed miss is left out: the model misreads it as a distance.
        number = re.sub(r"^.*\(Shot (\d+)\)$", r"\1", str(s["id"]))  # Without the date, which the model misreads.
        lines.append(f"- Shot {number} ({s['pins_standing_start']} pins before, {s['pins_standing_end']} left after, "
                     f"{s['ball_speed_mph']} mph): {misses}")
    result = [s for s in result if s["misses"] is not None]
    if not result:
        return "\n".join(lines)
    lines.append("Pattern across these shots:")
    for point, label in labels.items():
        values = [s["misses"][point] for s in result]
        right, left = sum(v < 0 for v in values), sum(v > 0 for v in values)
        lines.append(f"- {label}: {right} missed right, {left} missed left, {len(values) - right - left} on target.")
    largest = max(labels, key=lambda p: sum(abs(s["misses"][p]) for s in result))
    if any(s["total_miss"] for s in result):
        lines.append(f"Measuring point with the largest misses: {labels[largest]}.")
        net = sum(s["misses"][largest] for s in result)
        if name == "get_worst_shots" and net:
            fix = "left" if net < 0 else "right"
            lines.append(f"Suggested tip: these misses lean {'right' if net < 0 else 'left'} at the {labels[largest]}, "
                         f"so try bringing the ball further {fix} there.")
        else:
            lines.append(f"Suggested tip: pay the most attention to hitting your target at the {labels[largest]}.")
    return "\n".join(lines)


# Return the message to show when a function matched no shots, or None if it found some.
def no_match_message(name, result):
    if name == "get_accuracy" and result["shot_count"] == 0:
        return "There are no shots with all 10 pins standing and a recorded target in your data yet, so I can't measure your accuracy."
    if name == "get_stats":
        empty = not result["strikes"]["attempts"] and not result["spares"]["attempts"]
        return "There are no shots in your data yet, so there are no stats to show." if empty else None
    if name == "get_strike_shots" and not result:
        return "There are no strikes in your shot data yet. Keep bowling! You can ask to see your best shots instead."
    if name == "get_spare_shots" and not result:
        return "There are no spare attempts in your shot data yet."
    if not result:
        return "There are no shots with recorded targets in your data yet. Add some to data/shots.json and ask again."
    return None


# Answer one question end to end and return the answer text plus the shots whose videos should be shown.
def answer_question(question):
    question = (question or "").strip()
    if not question:
        raise CoachError("Please type a question about your shots first.")
    if len(question) > 500:
        raise CoachError("That question is very long. Please keep it under 500 characters.")

    shots.load_shots()  # Fail on bad data before spending any tokens.
    client, provider, model, extra_body = get_client()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    choice = ask_model(client, provider, model, extra_body, messages, tools=TOOLS)
    if not choice.tool_calls:
        return {"answer": OFF_TOPIC_MESSAGE, "function": None, "shots": []}

    call = choice.tool_calls[0]
    name = call.function.name
    result = run_tool(name, call.function.arguments)
    empty = no_match_message(name, result)
    if empty:
        return {"answer": empty, "function": name, "shots": []}

    messages += [
        {"role": "assistant", "content": "", "tool_calls": [{
            "id": call.id, "type": "function",
            "function": {"name": name, "arguments": call.function.arguments or "{}"},
        }]},
        {"role": "tool", "tool_call_id": call.id, "content": data_for_model(name, result)},
    ]
    reply = ask_model(client, provider, model, extra_body, messages)
    text = re.sub(r"<think>.*?</think>", "", reply.content or "", flags=re.DOTALL).strip()
    text = re.sub(r"(?im)^\W*Suggested tip:.*\n*", "", text).strip()  # The model sometimes echoes this instruction.
    if name in TABLE_FUNCTIONS:  # The page draws these as aligned tables, so drop any copy the model typed out.
        listing = r"(?im)^\s*(?:[-*\u2022]|\d+\.|\W*(?:shot \d|pattern across|measuring point with|here are)).*(?:\n|$)"
        text = re.sub(r"\n{3,}", "\n\n", re.sub(listing, "", text)).strip()
    if not text:
        raise CoachError("The AI returned an empty answer. Please try asking again.")

    return {"answer": text, "function": name, "shots": result if isinstance(result, list) else [],
            "stats": result if name == "get_stats" else None}


if __name__ == "__main__":
    try:
        print(json.dumps(answer_question(" ".join(sys.argv[1:])), indent=2))
    except (CoachError, shots.DataError) as e:
        print(f"Error: {e}")
