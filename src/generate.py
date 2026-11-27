"""Generate floor plans by calling LLMs with structured prompts."""

import json
import os
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(env_path: Path | None = None) -> None:
    """Load key=value pairs from .env into os.environ if not already set."""
    path = env_path or (ROOT_DIR / ".env")
    if not path.exists():
        return
    with open(path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip("'\"")
            if key and key not in os.environ:
                os.environ[key] = val


_load_dotenv()

SUPPORTED_MODELS = {
    "gemini-3.5-flash": {"provider": "google", "model": "gemini-3.5-flash"},
    "gpt-4o": {"provider": "openai", "model": "gpt-4o"},
    "claude-sonnet-4-6": {"provider": "anthropic", "model": "claude-sonnet-4-6"},
}

TYPOLOGIES = ["housing", "museum", "mall"]

RAW_DIR = Path(__file__).resolve().parent.parent / "outputs" / "raw"
PLANS_DIR = Path(__file__).resolve().parent.parent / "outputs" / "plans"
SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "plan_schema.json"
BRIEFS_DIR = Path(__file__).resolve().parent.parent / "briefs"


def load_brief(typology: str) -> dict:
    """Load a brief JSON file by typology name."""
    with open(BRIEFS_DIR / f"{typology}.json", "r", encoding="utf-8") as f:
        return json.load(f)


def load_schema() -> dict:
    """Load the plan schema."""
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def build_prompt(brief: dict, schema: dict) -> str:
    """Build the full prompt from a brief template and schema."""
    template = brief["prompt_template"]
    prompt = template.replace("{schema}", json.dumps(schema, indent=2))
    prompt = prompt.replace("{plot.width}", str(brief["plot"]["width"]))
    prompt = prompt.replace("{plot.height}", str(brief["plot"]["height"]))
    return prompt


def call_google(prompt: str, model_name: str) -> str:
    """Call Google Gemini API."""
    from google import genai
    client = genai.Client()
    response = client.models.generate_content(model=model_name, contents=prompt)
    return response.text or ""


def call_openai(prompt: str, model_name: str) -> str:
    """Call OpenAI API."""
    from openai import OpenAI
    client = OpenAI()
    response = client.chat.completions.create(
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
    )
    return response.choices[0].message.content or ""


def call_anthropic(prompt: str, model_name: str) -> str:
    """Call Anthropic Claude API."""
    from anthropic import Anthropic
    client = Anthropic()
    response = client.messages.create(
        model=model_name,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


PROVIDERS = {
    "google": call_google,
    "openai": call_openai,
    "anthropic": call_anthropic,
}


def extract_json(raw_text: str) -> str:
    """Extract JSON from LLM response (strip markdown fences, etc.)."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = [l for l in lines[1:] if l.strip() != "```"]
        text = "\n".join(lines)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]
    return text


def generate(
    model_key: str,
    typology: str,
    run_id: int = 1,
    *,
    save: bool = True,
    dry_run: bool = False,
) -> dict:
    """Generate a floor plan using an LLM.

    Returns dict with keys: model, typology, run_id, raw, plan (or error).
    """
    if model_key not in SUPPORTED_MODELS:
        raise ValueError(f"Unknown model: {model_key}. Choose from: {list(SUPPORTED_MODELS)}")

    model_info = SUPPORTED_MODELS[model_key]
    brief = load_brief(typology)
    schema = load_schema()
    prompt = build_prompt(brief, schema)

    if dry_run:
        return {
            "model": model_key,
            "typology": typology,
            "run_id": run_id,
            "prompt": prompt,
            "dry_run": True,
        }

    provider_fn = PROVIDERS[model_info["provider"]]

    print(f"[generate] Calling {model_key} for {typology} (run {run_id})...")
    t0 = time.time()
    try:
        raw_text = provider_fn(prompt, model_info["model"])
    except Exception as e:
        elapsed = time.time() - t0
        return {
            "model": model_key,
            "typology": typology,
            "run_id": run_id,
            "elapsed_s": round(elapsed, 2),
            "error": f"API call error: {e}",
        }
    elapsed = time.time() - t0
    print(f"[generate] Response received in {elapsed:.1f}s")

    result = {
        "model": model_key,
        "typology": typology,
        "run_id": run_id,
        "elapsed_s": round(elapsed, 2),
        "raw": raw_text,
    }

    try:
        json_str = extract_json(raw_text)
        plan = json.loads(json_str)
        result["plan"] = plan
    except (json.JSONDecodeError, Exception) as e:
        result["error"] = f"JSON parse error: {e}"

    if save:
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        PLANS_DIR.mkdir(parents=True, exist_ok=True)
        tag = f"{model_key}_{typology}_run{run_id}"
        with open(RAW_DIR / f"{tag}.txt", "w", encoding="utf-8") as f:
            f.write(raw_text)
        if "plan" in result:
            with open(PLANS_DIR / f"{tag}.json", "w", encoding="utf-8") as f:
                json.dump(result["plan"], f, indent=2)

    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate floor plans with LLMs")
    parser.add_argument("--model", required=True, choices=[*SUPPORTED_MODELS.keys(), "all"])
    parser.add_argument("--typology", required=True, choices=[*TYPOLOGIES, "all"])
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true", help="Print prompt metadata without calling API")
    args = parser.parse_args()

    models = list(SUPPORTED_MODELS.keys()) if args.model == "all" else [args.model]
    typologies = TYPOLOGIES if args.typology == "all" else [args.typology]

    for m in models:
        for t in typologies:
            for run_id in range(1, args.runs + 1):
                result = generate(m, t, run_id, dry_run=args.dry_run)
                if args.dry_run:
                    print(f"[dry-run] {m} / {t} / run{run_id}: prompt length = {len(result['prompt'])} chars")
                elif "error" in result:
                    print(f"  Error: {result['error']}")
                else:
                    n_rooms = len(result["plan"].get("rooms", []))
                    print(f"  Generated plan with {n_rooms} rooms")
