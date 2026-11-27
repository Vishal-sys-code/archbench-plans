"""Parse, validate, and compute parse rates for ArchBench floor plan JSON outputs."""

import csv
import json
import re
from pathlib import Path

import jsonschema

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "plan_schema.json"


class PlanSemanticError(ValueError):
    """Raised when a schema-valid plan violates structural invariants."""


def load_schema() -> dict:
    """Load the JSON schema from disk."""
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_json(raw_text: str) -> str:
    """Extract JSON from an LLM response.

    Handles plain JSON, markdown code fences, and reasoning-before-JSON responses
    by preferring the last fenced JSON block when present.
    """
    text = raw_text.strip()
    if not text:
        return ""

    # Look for fenced blocks (prefer the last one for plan-then-output responses)
    fenced = re.findall(r"```(?:json)?\s*\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    for block in reversed(fenced):
        candidate = block.strip()
        if candidate.startswith("{"):
            return candidate

    # Fallback: scan forward from the first '{' for a balanced top-level JSON object.
    # If truncated before closing, return from first '{' onward so json.loads fails cleanly.
    start = text.find("{")
    if start == -1:
        return text
    depth = 0
    in_str = False
    escape = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if escape:
            escape = False
            continue
        if ch == "\\" and in_str:
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : idx + 1]

    return text[start:]


def validate_semantics(plan: dict) -> None:
    """Verify structural invariants that JSON Schema cannot express."""
    seen_ids: set[str] = set()
    for room in plan["rooms"]:
        rid = room["id"]
        if rid == "outside":
            raise PlanSemanticError("Room id 'outside' is reserved for exterior doors.")
        if rid in seen_ids:
            raise PlanSemanticError(f"Duplicate room id: '{rid}'.")
        seen_ids.add(rid)


def parse_plan(
    plan_data: dict | str,
    *,
    schema: dict | None = None,
    check_semantics: bool = True,
) -> dict:
    """Validate plan_data against the schema and return the parsed plan.

    Args:
        plan_data: Either a dict (already parsed) or a JSON string.
        schema: Optional pre-loaded schema dict. Loaded from disk if None.
        check_semantics: Also check unique room IDs and reserved names.

    Returns:
        The validated plan dict.

    Raises:
        jsonschema.ValidationError: If the plan does not match the schema.
        json.JSONDecodeError: If plan_data is a string that is not valid JSON.
        PlanSemanticError: If room IDs are duplicated or reserved.
    """
    if isinstance(plan_data, str):
        plan_data = json.loads(plan_data)

    if schema is None:
        schema = load_schema()

    jsonschema.validate(instance=plan_data, schema=schema)
    if check_semantics:
        validate_semantics(plan_data)
    return plan_data


def load_plan(path: str | Path) -> dict:
    """Load a plan from a JSON file and validate it."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return parse_plan(data)


def _infer_raw_metadata(path: Path, raw_root: Path) -> tuple[str, str, str, int]:
    """Infer (model, brief_id, typology, run_id) from raw file path."""
    rel = path.relative_to(raw_root)
    stem = path.stem

    run_match = re.match(r"^(.+)_run(\d+)$", stem)
    run_id = int(run_match.group(2)) if run_match else 1
    prefix = run_match.group(1) if run_match else stem

    if len(rel.parts) >= 2:
        model = rel.parts[0]
        brief_id = prefix
    else:
        typo_match = re.match(r"^(.+?)_((?:housing|museum|mall)(?:_\d+)?)$", prefix)
        if typo_match:
            model, brief_id = typo_match.group(1), typo_match.group(2)
        else:
            model, brief_id = "unknown", prefix

    typology = "unknown"
    for t in ("housing", "museum", "mall"):
        if t in brief_id:
            typology = t
            break

    return model, brief_id, typology, run_id


def compute_parse_rates(
    raw_dir: str | Path,
    *,
    out_csv: str | Path | None = None,
) -> dict:
    """Validate all raw LLM outputs in raw_dir and compute parse rates by model.

    Counts invalid JSON or schema mismatches as validity failures (never retries).
    """
    raw_root = Path(raw_dir)
    schema = load_schema()
    files = sorted(raw_root.rglob("*.txt"))

    records: list[dict] = []
    by_model: dict[str, dict[str, int]] = {}

    for path in files:
        model, brief_id, typology, run_id = _infer_raw_metadata(path, raw_root)
        raw_text = path.read_text(encoding="utf-8", errors="replace")

        valid_json = False
        valid_schema = False
        error_msg = ""

        if raw_text.startswith("[API_ERROR]"):
            error_msg = raw_text.strip().splitlines()[0]
        else:
            try:
                extracted = extract_json(raw_text)
                parsed = json.loads(extracted)
                valid_json = True
                parse_plan(parsed, schema=schema)
                valid_schema = True
            except Exception as e:
                error_msg = getattr(e, "message", None) or str(e)

        stats = by_model.setdefault(
            model, {"total": 0, "valid_json": 0, "valid_schema": 0, "api_error": 0}
        )
        stats["total"] += 1
        if raw_text.startswith("[API_ERROR]"):
            stats["api_error"] += 1
        if valid_json:
            stats["valid_json"] += 1
        if valid_schema:
            stats["valid_schema"] += 1

        records.append({
            "model": model,
            "brief_id": brief_id,
            "typology": typology,
            "run_id": run_id,
            "valid_json": valid_json,
            "valid_schema": valid_schema,
            "error": error_msg.replace("\n", " ")[:300],
            "raw_path": str(path),
        })

    if out_csv:
        out_path = Path(out_csv)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "model", "brief_id", "typology", "run_id",
            "valid_json", "valid_schema", "error", "raw_path",
        ]
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(records)

    summary = {}
    for model, s in sorted(by_model.items()):
        total = s["total"]
        summary[model] = {
            **s,
            "json_rate": round(s["valid_json"] / total, 4) if total else 0.0,
            "schema_rate": round(s["valid_schema"] / total, 4) if total else 0.0,
        }

    return {"summary": summary, "records": records}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Validate plan JSON or compute raw parse rates")
    parser.add_argument("plan", nargs="?", help="Path to a single plan JSON file")
    parser.add_argument("--dir", default=None, help="Directory of raw .txt outputs to score parse rate")
    parser.add_argument("--out", default=None, help="Optional CSV output path for --dir")
    args = parser.parse_args()

    if args.dir:
        report = compute_parse_rates(args.dir, out_csv=args.out)
        print("Parse Rate Summary:")
        for model, s in report["summary"].items():
            print(
                f"  {model:20s} | total={s['total']:3d} | "
                f"valid_json={s['valid_json']:3d} ({s['json_rate']:.1%}) | "
                f"valid_schema={s['valid_schema']:3d} ({s['schema_rate']:.1%}) | "
                f"api_errors={s['api_error']}"
            )
    elif args.plan:
        plan = load_plan(args.plan)
        print(f"Plan is valid. {len(plan['rooms'])} rooms, {len(plan['doors'])} doors.")
    else:
        parser.print_help()
