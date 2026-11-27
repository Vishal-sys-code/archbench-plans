"""Parse and validate floor plan JSON against the ArchBench schema."""

import json
from pathlib import Path

import jsonschema

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "plan_schema.json"


class PlanSemanticError(ValueError):
    """Raised when a schema-valid plan violates structural invariants."""


def load_schema() -> dict:
    """Load the JSON schema from disk."""
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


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


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python parse.py <plan.json>")
        sys.exit(1)
    plan = load_plan(sys.argv[1])
    print(f"Plan is valid. {len(plan['rooms'])} rooms, {len(plan['doors'])} doors.")
