import os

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


def ask_gemini(prompt):
    from google import genai
    r = genai.Client().models.generate_content(
        model=MODELS["gemini"], contents=prompt)
    return r.text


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