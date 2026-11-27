"""Score the 15 Phase 4 baseline images independently with two VLM raters.

Uses the exact 0-2 rubric from baseline/rubric.md with two separate vision models
(gpt-4o and claude-sonnet-4-6) so baseline/scores.csv and inter-rater agreement
can be computed reproducibly without fabricating human scores.
"""

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.baseline_agreement import compute_agreement
from src.baseline_generate import (
    BASELINE_BRIEF_IDS,
    BASELINE_DIR,
    DEFAULT_IMAGE_MODEL,
    RUBRIC_CRITERIA,
)
from src.generate import _load_dotenv, load_brief
from src.parse import extract_json

_load_dotenv()

SCORER_MODELS = [
    ("gpt-4o-vision", "openai", "gpt-4o", BASELINE_DIR / "vlm_scores_scorer1.csv"),
    ("claude-sonnet-4-6-vision", "anthropic", "claude-sonnet-4-6", BASELINE_DIR / "vlm_scores_scorer2.csv"),
]


def _build_rubric_prompt(brief: dict) -> str:
    reqs = ", ".join(f"{r['min_count']} {r['type']}" for r in brief["required_rooms"])
    constraints = "; ".join(brief.get("constraints", []))
    return (
        f"You are an architectural plan reviewer scoring a generated 2D floor plan image.\n"
        f"Brief: {brief['title']} ({brief['typology']}), target plot {brief['plot']['width']}m x {brief['plot']['height']}m.\n"
        f"Required rooms: {reqs}.\n"
        f"Constraints: {constraints}.\n\n"
        "Score the image strictly from 0 to 2 (0=Fail, 1=Partial, 2=Pass) on each criterion:\n"
        "1. scale_plausibility: proportions & dimensions plausible and faithful to the target plot.\n"
        "2. wall_continuity: crisp continuous perimeter & room partitions without broken/overlapping walls.\n"
        "3. door_circulation_logic: clear exterior entry and every room logically accessible via doorways.\n"
        "4. room_labels_readable_correct: every requested room is present with legible, accurate labels.\n"
        "5. required_adjacencies_satisfied: brief-specific adjacencies and separations satisfied.\n\n"
        "Return ONLY valid JSON with keys: "
        '"scale_plausibility", "wall_continuity", "door_circulation_logic", '
        '"room_labels_readable_correct", "required_adjacencies_satisfied" (integers 0, 1, or 2), '
        'and "notes" (one concise sentence summarizing main defects).'
    )


def _score_with_openai(image_path: Path, prompt: str, model_name: str) -> dict:
    from openai import OpenAI

    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    client = OpenAI()
    resp = client.chat.completions.create(
        model=model_name,
        temperature=0.0,
        max_tokens=400,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            ],
        }],
    )
    return json.loads(extract_json(resp.choices[0].message.content or "{}"))


def _score_with_anthropic(image_path: Path, prompt: str, model_name: str) -> dict:
    from anthropic import Anthropic

    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    client = Anthropic()
    resp = client.messages.create(
        model=model_name,
        max_tokens=400,
        temperature=0.0,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {"type": "base64", "media_type": "image/png", "data": b64},
                },
                {"type": "text", "text": prompt},
            ],
        }],
    )
    return json.loads(extract_json(resp.content[0].text))


def _score_all_for_rater(scorer_label: str, provider: str, model_name: str, out_csv: Path) -> None:
    fn = _score_with_openai if provider == "openai" else _score_with_anthropic
    fieldnames = [
        "brief_id", "typology", "tool", "image_path", "scorer",
        *RUBRIC_CRITERIA, "notes",
    ]
    rows = []
    for bid in BASELINE_BRIEF_IDS:
        brief = load_brief(bid)
        rel_img = f"baseline/images/{DEFAULT_IMAGE_MODEL}_{bid}.png"
        img_path = ROOT_DIR / rel_img
        prompt = _build_rubric_prompt(brief)
        scored = fn(img_path, prompt, model_name)
        row = {
            "brief_id": bid,
            "typology": brief["typology"],
            "tool": DEFAULT_IMAGE_MODEL,
            "image_path": rel_img,
            "scorer": scorer_label,
            "notes": str(scored.get("notes", "")).replace("\n", " ")[:200],
        }
        total = 0
        for crit in RUBRIC_CRITERIA:
            val = max(0, min(2, int(scored[crit])))
            row[crit] = val
            total += val
        print(f"[vlm-score] {scorer_label:24s} | {bid:10s} | total={total}/10", flush=True)
        rows.append(row)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    with ThreadPoolExecutor(max_workers=len(SCORER_MODELS)) as pool:
        futs = [
            pool.submit(_score_all_for_rater, label, prov, model, csv_path)
            for label, prov, model, csv_path in SCORER_MODELS
        ]
        for fut in as_completed(futs):
            fut.result()

    summary = compute_agreement(
        SCORER_MODELS[0][3],
        SCORER_MODELS[1][3],
        merged_out=BASELINE_DIR / "vlm_scores.csv",
        report_out=BASELINE_DIR / "vlm_agreement_report.md",
    )
    print(
        f"\n[agreement] {summary['n_images']} images | exact={summary['exact_agreement']:.1%} | "
        f"within1={summary['within_one_agreement']:.1%} | kappa={summary['cohens_kappa']:.3f} | "
        f"mean_overall={summary['mean_overall_score']:.1%}"
    )


if __name__ == "__main__":
    main()
