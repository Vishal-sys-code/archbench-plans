"""Generate floor plans by calling LLMs with structured prompts."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import os
import random
import re
import sys
import threading
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.parse import extract_json, load_schema, parse_plan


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
PROMPT_STYLES = ["plain", "few_shot", "plan_then_output"]

DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_TOKENS = 16384
DEFAULT_MAX_RETRIES = 3

RAW_DIR = ROOT_DIR / "outputs" / "raw"
PLANS_DIR = ROOT_DIR / "outputs" / "plans"
RUN_LOG_PATH = ROOT_DIR / "outputs" / "run_log.jsonl"
SCHEMA_PATH = ROOT_DIR / "schema" / "plan_schema.json"
BRIEFS_DIR = ROOT_DIR / "briefs"

_LOG_LOCK = threading.Lock()

FEW_SHOT_EXAMPLE = {
    "plot": {"width": 12.0, "height": 10.0},
    "rooms": [
        {"id": "r1", "type": "living",   "x": 0.0,  "y": 5.0, "w": 6.0, "h": 5.0},
        {"id": "r2", "type": "kitchen",  "x": 6.0,  "y": 5.0, "w": 4.0, "h": 3.0},
        {"id": "r3", "type": "dining",   "x": 6.0,  "y": 8.0, "w": 4.0, "h": 2.0},
        {"id": "r4", "type": "hallway",  "x": 0.0,  "y": 3.0, "w": 10.0, "h": 2.0},
        {"id": "r5", "type": "bedroom",  "x": 0.0,  "y": 0.0, "w": 5.0, "h": 3.0},
        {"id": "r6", "type": "bedroom",  "x": 5.0,  "y": 0.0, "w": 5.0, "h": 3.0},
        {"id": "r7", "type": "bathroom", "x": 10.0, "y": 0.0, "w": 2.0, "h": 5.0},
    ],
    "doors": [
        {"a": "outside", "b": "r1", "width": 1.0},
        {"a": "r1", "b": "r4", "width": 0.9},
        {"a": "r2", "b": "r3", "width": 0.9},
        {"a": "r1", "b": "r3", "width": 0.9},
        {"a": "r4", "b": "r5", "width": 0.9},
        {"a": "r4", "b": "r6", "width": 0.9},
        {"a": "r4", "b": "r7", "width": 0.9},
        {"a": "r4", "b": "r2", "width": 0.9},
    ],
    "windows": [
        {"room": "r1", "wall": "west",  "width": 1.5},
        {"room": "r5", "wall": "south", "width": 1.2},
        {"room": "r6", "wall": "south", "width": 1.2},
    ],
}


def load_brief(brief_id: str, *, briefs_dir: Path = BRIEFS_DIR) -> dict:
    """Load a brief JSON file by ID or typology stem."""
    path = Path(briefs_dir) / f"{brief_id}.json"
    with open(path, "r", encoding="utf-8") as f:
        brief = json.load(f)
    brief.setdefault("id", brief_id)
    return brief


def discover_briefs(
    typology: str | None = None,
    *,
    suite_only: bool = True,
    briefs_dir: Path = BRIEFS_DIR,
) -> list[str]:
    """Return sorted brief IDs from briefs_dir.

    When suite_only=True, returns the numbered benchmark briefs (e.g. housing_01..10).
    """
    brief_ids = []
    for path in sorted(Path(briefs_dir).glob("*.json")):
        stem = path.stem
        if suite_only and not re.search(r"_\d+$", stem):
            continue
        if typology and typology != "all":
            if not stem.startswith(f"{typology}_") and stem != typology:
                continue
        brief_ids.append(stem)
    return brief_ids


def build_prompt(brief: dict, schema: dict, *, style: str = "plain") -> str:
    """Build the full prompt from a brief, schema, and prompt style."""
    if style not in PROMPT_STYLES:
        raise ValueError(f"Unknown prompt style: {style}. Choose from {PROMPT_STYLES}")

    base = brief["prompt_template"]
    base = base.replace("{schema}", json.dumps(schema, indent=2))
    base = base.replace("{plot.width}", str(brief["plot"]["width"]))
    base = base.replace("{plot.height}", str(brief["plot"]["height"]))

    if style == "plain":
        return (
            base
            + "\n\nIMPORTANT: Return ONLY raw valid JSON matching the schema. "
            "No markdown commentary, no explanation."
        )

    if style == "few_shot":
        example_str = json.dumps(FEW_SHOT_EXAMPLE, indent=2)
        return (
            base
            + "\n\nHere is one worked valid example for a 12.0m x 10.0m housing plot "
            "(notice rooms tile without overlap, share walls along doors, and all rooms reach 'outside'):\n"
            f"{example_str}\n\n"
            "Now generate the plan for the requested brief above. "
            "IMPORTANT: Return ONLY raw valid JSON, no commentary."
        )

    # plan_then_output
    return (
        base
        + "\n\nBefore emitting the JSON, briefly plan the exact coordinates (x, y, w, h) "
        "of each room to verify zero overlaps, plot containment, shared walls for every door, "
        "and reachability from 'outside'. Then output the final JSON inside a single ```json ... ``` code block."
    )


def call_google(prompt: str, model_name: str, *, temperature: float, max_tokens: int) -> str:
    """Call Google Gemini API with fixed generation config."""
    from google import genai
    from google.genai import types

    client = genai.Client()
    config = types.GenerateContentConfig(
        temperature=temperature,
        max_output_tokens=max_tokens,
    )
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=config,
    )
    return response.text or ""


def call_openai(prompt: str, model_name: str, *, temperature: float, max_tokens: int) -> str:
    """Call OpenAI API with fixed generation config."""
    from openai import OpenAI

    client = OpenAI()
    response = client.chat.completions.create(
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content or ""


def call_anthropic(prompt: str, model_name: str, *, temperature: float, max_tokens: int) -> str:
    """Call Anthropic Claude API with fixed generation config."""
    from anthropic import Anthropic

    client = Anthropic()
    response = client.messages.create(
        model=model_name,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


PROVIDERS = {
    "google": call_google,
    "openai": call_openai,
    "anthropic": call_anthropic,
}


def _is_transient_api_error(exc: Exception) -> bool:
    """Return True if exc is a rate-limit, timeout, or transient server error."""
    msg = str(exc).lower()
    non_transient = (
        "400", "401", "403", "404",
        "invalid_api_key", "not_found", "permission_denied",
        "generaterequestsperday", "per day limit",
    )
    if any(tok in msg for tok in non_transient):
        return False
    transient = (
        "429", "500", "502", "503", "504",
        "rate", "quota", "timeout", "timed out", "temporarily",
        "unavailable", "overloaded", "connection", "reset",
    )
    return any(tok in msg for tok in transient)


def _call_with_retry(
    provider_fn,
    prompt: str,
    model_name: str,
    *,
    temperature: float,
    max_tokens: int,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> tuple[str, int]:
    """Call provider_fn with exponential backoff on transient API errors."""
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            text = provider_fn(
                prompt,
                model_name,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return text, attempt
        except Exception as exc:
            last_exc = exc
            if attempt >= max_retries or not _is_transient_api_error(exc):
                raise
            delay = min(30.0, (2 ** attempt) + random.uniform(0.2, 1.0))
            print(f"  [retry {attempt}/{max_retries}] transient API error; sleeping {delay:.1f}s...")
            time.sleep(delay)
    assert last_exc is not None
    raise last_exc


def _append_run_log(entry: dict, log_path: Path = RUN_LOG_PATH) -> None:
    """Append a single JSONL record to the run log safely."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with _LOG_LOCK:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


def generate(
    model_key: str,
    brief_id: str,
    run_id: int = 1,
    *,
    style: str = "plain",
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    save: bool = True,
    dry_run: bool = False,
    briefs_dir: Path = BRIEFS_DIR,
    output_dir: Path | None = None,
    log_path: Path | None = None,
) -> dict:
    """Generate a floor plan using an LLM and save raw output + run log.

    Note: Invalid JSON or schema mismatches are NOT retried—they are logged as
    validity-layer failures. Only transient API/network errors are retried.
    """
    if model_key not in SUPPORTED_MODELS:
        raise ValueError(f"Unknown model: {model_key}. Choose from: {list(SUPPORTED_MODELS)}")

    out_root = Path(output_dir) if output_dir else (ROOT_DIR / "outputs")
    raw_dir = out_root / "raw"
    plans_dir = out_root / "plans"
    effective_log = log_path or (out_root / "run_log.jsonl")

    model_info = SUPPORTED_MODELS[model_key]
    brief = load_brief(brief_id, briefs_dir=briefs_dir)
    typology = brief["typology"]
    schema = load_schema()
    prompt = build_prompt(brief, schema, style=style)

    if dry_run:
        return {
            "model": model_key,
            "model_version": model_info["model"],
            "brief_id": brief_id,
            "typology": typology,
            "run_id": run_id,
            "prompt_style": style,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "prompt": prompt,
            "dry_run": True,
        }

    raw_file = raw_dir / model_key / f"{brief_id}_run{run_id}.txt"
    plan_file = plans_dir / model_key / f"{brief_id}_run{run_id}.json"

    provider_fn = PROVIDERS[model_info["provider"]]
    timestamp_utc = datetime.now(timezone.utc).isoformat()
    print(f"[generate] {model_key} | {brief_id} | run {run_id} | style={style}...")
    t0 = time.time()

    raw_text = ""
    attempts = 0
    status = "ok"
    error_msg = ""
    valid_json = False
    valid_schema = False
    plan = None

    try:
        raw_text, attempts = _call_with_retry(
            provider_fn,
            prompt,
            model_info["model"],
            temperature=temperature,
            max_tokens=max_tokens,
            max_retries=max_retries,
        )
    except Exception as exc:
        elapsed = round(time.time() - t0, 2)
        status = "api_error"
        error_msg = f"API call error: {exc}"
        if save:
            raw_file.parent.mkdir(parents=True, exist_ok=True)
            raw_file.write_text(f"[API_ERROR] {error_msg}\n", encoding="utf-8")
        log_entry = {
            "timestamp_utc": timestamp_utc,
            "model": model_key,
            "model_version": model_info["model"],
            "provider": model_info["provider"],
            "brief_id": brief_id,
            "typology": typology,
            "run_id": run_id,
            "prompt_style": style,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "attempts": attempts or max_retries,
            "elapsed_s": elapsed,
            "status": status,
            "valid_json": False,
            "valid_schema": False,
            "raw_path": str(raw_file) if save else None,
            "plan_path": None,
            "error": error_msg,
        }
        if save:
            _append_run_log(log_entry, effective_log)
        return {**log_entry, "raw": raw_text}

    elapsed = round(time.time() - t0, 2)

    # Parse JSON & validate schema (NO retry on invalid JSON)
    try:
        json_str = extract_json(raw_text)
        plan = json.loads(json_str)
        valid_json = True
        parse_plan(plan, schema=schema)
        valid_schema = True
    except Exception as exc:
        status = "schema_error" if valid_json else "parse_error"
        error_msg = getattr(exc, "message", None) or str(exc)

    if save:
        raw_file.parent.mkdir(parents=True, exist_ok=True)
        raw_file.write_text(raw_text, encoding="utf-8")
        if valid_json and plan is not None:
            plan_file.parent.mkdir(parents=True, exist_ok=True)
            with open(plan_file, "w", encoding="utf-8") as f:
                json.dump(plan, f, indent=2)

    log_entry = {
        "timestamp_utc": timestamp_utc,
        "model": model_key,
        "model_version": model_info["model"],
        "provider": model_info["provider"],
        "brief_id": brief_id,
        "typology": typology,
        "run_id": run_id,
        "prompt_style": style,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "attempts": attempts,
        "elapsed_s": elapsed,
        "status": status,
        "valid_json": valid_json,
        "valid_schema": valid_schema,
        "raw_path": str(raw_file) if save else None,
        "plan_path": str(plan_file) if (save and valid_json) else None,
        "error": error_msg,
    }
    if save:
        _append_run_log(log_entry, effective_log)

    result = {**log_entry, "raw": raw_text}
    if plan is not None:
        result["plan"] = plan
    return result


def _already_done(model_key: str, brief_id: str, run_id: int, *, raw_dir: Path = RAW_DIR) -> bool:
    """Return True if a non-error raw output file already exists for this run."""
    raw_file = Path(raw_dir) / model_key / f"{brief_id}_run{run_id}.txt"
    if not raw_file.exists() or raw_file.stat().st_size == 0:
        return False
    first_line = raw_file.read_text(encoding="utf-8", errors="replace").splitlines()[0]
    return not first_line.startswith("[API_ERROR]")


def run_batch(
    models: list[str],
    brief_ids: list[str],
    *,
    runs: int = 3,
    style: str = "plain",
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    resume: bool = False,
    dry_run: bool = False,
    parallel_providers: bool = True,
    briefs_dir: Path = BRIEFS_DIR,
    output_dir: Path | None = None,
) -> list[dict]:
    """Run generation across models, briefs, and runs.

    Executes each provider on its own sequential worker so providers run in
    parallel without hitting single-provider rate limits.
    """
    out_root = Path(output_dir) if output_dir else (ROOT_DIR / "outputs")
    raw_dir = out_root / "raw"

    def _run_model(model_key: str) -> list[dict]:
        model_results = []
        for bid in brief_ids:
            for run_id in range(1, runs + 1):
                if resume and not dry_run and _already_done(model_key, bid, run_id, raw_dir=raw_dir):
                    print(f"[resume] skipping {model_key} | {bid} | run {run_id}")
                    continue
                res = generate(
                    model_key,
                    bid,
                    run_id,
                    style=style,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    dry_run=dry_run,
                    briefs_dir=briefs_dir,
                    output_dir=out_root,
                )
                if dry_run:
                    print(
                        f"[dry-run] {model_key} | {bid} | run {run_id} | "
                        f"style={style} | prompt={len(res['prompt'])} chars"
                    )
                elif res["status"] == "ok":
                    n_rooms = len(res.get("plan", {}).get("rooms", []))
                    print(
                        f"  OK {model_key} | {bid}_run{run_id}: "
                        f"{n_rooms} rooms ({res['elapsed_s']}s)"
                    )
                else:
                    print(
                        f"  FAIL ({res['status']}) {model_key} | {bid}_run{run_id}: "
                        f"{res['error'][:120]}"
                    )
                model_results.append(res)
        return model_results

    all_results: list[dict] = []
    if parallel_providers and len(models) > 1 and not dry_run:
        with ThreadPoolExecutor(max_workers=len(models)) as pool:
            futures = {pool.submit(_run_model, m): m for m in models}
            for fut in as_completed(futures):
                all_results.extend(fut.result())
    else:
        for m in models:
            all_results.extend(_run_model(m))
    return all_results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate floor plans with LLMs")
    parser.add_argument("--model", required=True, choices=[*SUPPORTED_MODELS.keys(), "all"])
    parser.add_argument(
        "--typology",
        default=None,
        choices=[*TYPOLOGIES, "all"],
        help="Run all numbered briefs for a typology (or 'all' for all 30 briefs)",
    )
    parser.add_argument(
        "--brief",
        default=None,
        help="Run a single brief ID (e.g. housing_01 or housing)",
    )
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--style", default="plain", choices=PROMPT_STYLES)
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument("--limit", type=int, default=None, help="Max number of briefs to run")
    parser.add_argument("--briefs-dir", default=str(BRIEFS_DIR), help="Directory containing brief JSONs")
    parser.add_argument("--output-dir", default=str(ROOT_DIR / "outputs"), help="Base output directory")
    parser.add_argument("--resume", action="store_true", help="Skip already completed non-error runs")
    parser.add_argument("--sequential", action="store_true", help="Disable cross-provider parallelism")
    parser.add_argument("--dry-run", action="store_true", help="Print prompt lengths without calling APIs")
    args = parser.parse_args()

    briefs_dir = Path(args.briefs_dir)
    output_dir = Path(args.output_dir)

    if args.brief:
        brief_ids = [args.brief]
    elif args.typology:
        brief_ids = discover_briefs(args.typology, suite_only=True, briefs_dir=briefs_dir)
        if not brief_ids and args.typology != "all":
            brief_ids = [args.typology]
    else:
        parser.error("Provide either --typology or --brief")

    if args.limit:
        brief_ids = brief_ids[: args.limit]

    models = list(SUPPORTED_MODELS.keys()) if args.model == "all" else [args.model]
    run_batch(
        models,
        brief_ids,
        runs=args.runs,
        style=args.style,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        resume=args.resume,
        dry_run=args.dry_run,
        parallel_providers=not args.sequential,
        briefs_dir=briefs_dir,
        output_dir=output_dir,
    )
