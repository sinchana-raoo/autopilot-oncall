import os
import time

from dotenv import load_dotenv

load_dotenv()

# Model names change often. If you get "model not found", copy the current
# name from that company's quickstart page and paste it here.
MODELS = {
    "openai": "gpt-5.5",
    "gemini": "gemini-3.5-flash",
    "anthropic": "claude-sonnet-5-5",
}

KEYS = {
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}


def ask_openai(prompt):
    from openai import OpenAI
    r = OpenAI().responses.create(model=MODELS["openai"], input=prompt)
    return r.output_text


# The first model comes from MODELS above. The other two are backups
# ("latest" names always point to a current model).
GEMINI_MODELS = [MODELS["gemini"], "gemini-flash-latest", "gemini-flash-lite-latest"]


def ask_gemini(prompt):
    from google import genai
    client = genai.Client()
    last_error = None
    for model in GEMINI_MODELS:
        for attempt in range(3):
            try:
                r = client.models.generate_content(model=model, contents=prompt)
                if r.text:
                    return r.text
                break  # empty answer, try the next model
            except Exception as e:
                last_error = e
                msg = str(e)
                if "503" in msg or "429" in msg or "UNAVAILABLE" in msg:
                    wait = 5 * (attempt + 1)
                    print(f"[ai] {model} is busy, retrying in {wait}s...")
                    time.sleep(wait)
                    continue
                print(f"[ai] {model} error: {msg[:120]}")
                break  # a different kind of error, try the next model
    raise last_error or RuntimeError("Gemini returned no text")


def ask_anthropic(prompt):
    import anthropic
    r = anthropic.Anthropic().messages.create(
        model=MODELS["anthropic"],
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}],
    )
    return r.content[0].text


PROVIDERS = {
    "openai": ask_openai,
    "gemini": ask_gemini,
    "anthropic": ask_anthropic,
}


def ask_ai(prompt):
    """Try each AI in the order from AI_PROVIDERS (in .env) until one works."""
    order = os.getenv("AI_PROVIDERS", "openai,gemini,anthropic").split(",")
    errors = []
    for name in [n.strip() for n in order]:
        if name not in PROVIDERS or not os.getenv(KEYS[name]):
            continue  # unknown provider or no key: skip it
        try:
            print(f"[ai] trying {name}...")
            return PROVIDERS[name](prompt)
        except Exception as e:
            print(f"[ai] {name} failed: {e}")
            errors.append(f"{name}: {e}")
    raise RuntimeError("No AI provider worked:\n" + "\n".join(errors))