"""Automated unit and integration tests for the ArchBench pipeline."""

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import jsonschema
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.baseline_agreement import compute_agreement
from src.baseline_generate import BASELINE_BRIEF_IDS, OBJECTIVE_CHECKLIST, RUBRIC_CRITERIA, build_image_prompt
from src.parse import PlanSemanticError, compute_parse_rates, load_plan, parse_plan
from src.evaluate import evaluate_plan, results_to_csv
from src.generate import (
    PROMPT_STYLES,
    _call_with_retry,
    build_prompt,
    discover_briefs,
    extract_json,
    load_brief,
    load_schema,
)
from src.render import render_plan

TESTS_DIR = ROOT / "tests"


class TestParsing(unittest.TestCase):
    def test_valid_good_plans(self):
        for name in (
            "good_housing.json", "good_housing_2.json",
            "good_museum.json", "good_museum_2.json",
            "good_mall.json", "good_mall_2.json",
        ):
            plan = load_plan(TESTS_DIR / name)
            self.assertIn("rooms", plan)

    def test_duplicate_room_id_rejected(self):
        bad = {
            "plot": {"width": 10.0, "height": 10.0},
            "rooms": [
                {"id": "r1", "type": "living", "x": 0, "y": 0, "w": 5, "h": 5},
                {"id": "r1", "type": "kitchen", "x": 5, "y": 0, "w": 3, "h": 3},
            ],
            "doors": [{"a": "outside", "b": "r1", "width": 1.0}],
        }
        with self.assertRaises(PlanSemanticError):
            parse_plan(bad)

    def test_reserved_outside_id_rejected(self):
        bad = {
            "plot": {"width": 10.0, "height": 10.0},
            "rooms": [
                {"id": "outside", "type": "living", "x": 0, "y": 0, "w": 5, "h": 5},
            ],
            "doors": [],
        }
        with self.assertRaises(PlanSemanticError):
            parse_plan(bad)

    def test_invalid_schema_rejected(self):
        with self.assertRaises(jsonschema.ValidationError):
            parse_plan({"plot": {"width": -5, "height": 10}, "rooms": [], "doors": []})


class TestEvaluation(unittest.TestCase):
    def _eval_file(self, filename: str, typology: str) -> dict:
        plan = load_plan(TESTS_DIR / filename)
        return evaluate_plan(plan, typology, plan_id=filename, model="test")

    def test_good_housing_passes_all(self):
        for fname in ("good_housing.json", "good_housing_2.json"):
            res = self._eval_file(fname, "housing")
            self.assertEqual(res["violations"], [], f"{fname}: {res['violations']}")
            self.assertEqual(res["scores"]["overall"]["score"], 1.0)

    def test_good_museum_passes_all(self):
        for fname in ("good_museum.json", "good_museum_2.json"):
            res = self._eval_file(fname, "museum")
            self.assertEqual(res["violations"], [], f"{fname}: {res['violations']}")
            self.assertEqual(res["scores"]["overall"]["score"], 1.0)

    def test_good_mall_passes_all(self):
        for fname in ("good_mall.json", "good_mall_2.json"):
            res = self._eval_file(fname, "mall")
            self.assertEqual(res["violations"], [], f"{fname}: {res['violations']}")
            self.assertEqual(res["scores"]["overall"]["score"], 1.0)

    def test_bad_housing_privacy_and_window_caught(self):
        res = self._eval_file("bad_housing_privacy_and_window.json", "housing")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("G6", rules)  # area < 85% of plot
        self.assertIn("H6", rules)  # bedroom missing declared exterior window
        self.assertIn("H7", rules)  # bathroom opens directly to living

    def test_bad_museum_order_and_staff_caught(self):
        res = self._eval_file("bad_museum_order_and_staff.json", "museum")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("M5", rules)  # g2 visited before g1
        self.assertIn("M6", rules)  # office opens directly to lobby & g2

    def test_bad_mall_access_and_service_caught(self):
        res = self._eval_file("bad_mall_access_and_service.json", "mall")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("ML6", rules)  # retail l6 only connects via l5, not corridor
        self.assertIn("ML7", rules)  # service l8 opens directly to food_court l4
        self.assertIn("ML8", rules)  # two exits spaced 4.0m < 5.0m

    def test_short_shared_wall_not_adjacent(self):
        plan = {
            "plot": {"width": 10.0, "height": 10.0},
            "rooms": [
                {"id": "r1", "type": "living",  "x": 0.0, "y": 0.0, "w": 5.0, "h": 4.0},
                {"id": "r2", "type": "kitchen", "x": 4.5, "y": 4.0, "w": 5.5, "h": 4.0},
            ],
            "doors": [{"a": "outside", "b": "r1", "width": 1.0}, {"a": "r1", "b": "r2", "width": 0.9}],
        }
        res = evaluate_plan(plan, "housing")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("C2", rules)  # shared wall 0.5m < 0.9m door
        self.assertIn("A1", rules)  # shared wall 0.5m < 0.8m meaningful adjacency

    def test_bad_overlap_caught(self):
        res = self._eval_file("bad_overlap.json", "housing")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("G2", rules)
        self.assertIn("C2", rules)

    def test_bad_unreachable_caught(self):
        res = self._eval_file("bad_unreachable.json", "housing")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("C1", rules)

    def test_bad_no_kitchen_caught(self):
        res = self._eval_file("bad_no_kitchen.json", "housing")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("H1", rules)

    def test_bad_museum_rules_caught(self):
        res = self._eval_file("bad_museum_disconnected.json", "museum")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("M2", rules)  # 4x4 gallery < 20 m²
        self.assertIn("M3", rules)  # lobby not directly on outside
        self.assertIn("M4", rules)  # m5 unreachable from lobby
        self.assertIn("A4", rules)  # storage m2 adjacent to lobby m1

    def test_bad_mall_rules_caught(self):
        res = self._eval_file("bad_mall_small_anchor.json", "mall")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("ML2", rules)  # anchor 36 < 50 m²
        self.assertIn("ML5", rules)  # anchor l4 unreachable from entrance
        self.assertIn("A4", rules)   # service l2 adjacent to entrance l1
        self.assertIn("C2", rules)   # door l1 <-> l7 shares no wall

    def test_unknown_door_room_caught(self):
        plan = {
            "plot": {"width": 12.0, "height": 10.0},
            "rooms": [
                {"id": "r1", "type": "living", "x": 0, "y": 0, "w": 5, "h": 4},
            ],
            "doors": [
                {"a": "outside", "b": "r1", "width": 1.0},
                {"a": "r1", "b": "r99", "width": 0.9},
            ],
        }
        res = evaluate_plan(plan, "housing")
        rules = {v["rule"] for v in res["violations"]}
        self.assertIn("C2", rules)

    def test_malformed_json_and_partial_schema_safe(self):
        res_bad_json = evaluate_plan("{not json", "housing")
        self.assertFalse(res_bad_json["valid_json"])
        self.assertEqual(res_bad_json["scores"]["overall"]["score"], 0.0)

        res_missing_rooms = evaluate_plan({"plot": {"width": 10, "height": 10}}, "housing")
        self.assertTrue(res_missing_rooms["valid_json"])
        self.assertFalse(res_missing_rooms["valid_schema"])
        self.assertEqual(res_missing_rooms["scores"]["overall"]["score"], 0.0)


class TestRenderAndGenerateHelpers(unittest.TestCase):
    def test_render_png_and_svg(self):
        plan = load_plan(TESTS_DIR / "good_housing.json")
        with tempfile.TemporaryDirectory() as tmpdir:
            png_path = Path(tmpdir) / "plan.png"
            svg_path = Path(tmpdir) / "plan.svg"
            fig1 = render_plan(plan, png_path, title="Test PNG")
            plt.close(fig1)
            fig2 = render_plan(plan, svg_path, title="Test SVG")
            plt.close(fig2)
            self.assertTrue(png_path.exists() and png_path.stat().st_size > 0)
            self.assertTrue(svg_path.exists() and svg_path.stat().st_size > 0)

    def test_results_csv_export(self):
        res = evaluate_plan(load_plan(TESTS_DIR / "good_housing.json"), "housing", plan_id="p1")
        with tempfile.TemporaryDirectory() as tmpdir:
            out_csv = Path(tmpdir) / "results.csv"
            results_to_csv([res], out_csv)
            with open(out_csv, "r", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["overall_score"], "1.0")
            self.assertEqual(rows[0]["G1"], "True")
            self.assertEqual(rows[0]["H6"], "True")
            self.assertEqual(rows[0]["M5"], "")

    def test_prompt_building_and_extract_json(self):
        schema = load_schema()
        for typo in ("housing", "museum", "mall"):
            for style in PROMPT_STYLES:
                prompt = build_prompt(load_brief(typo), schema, style=style)
                self.assertNotIn("{schema}", prompt)
                self.assertNotIn("{plot.width}", prompt)
        fenced = "Reasoning {not json}\n```json\n{\"a\": 1}\n```\nDone."
        self.assertEqual(json.loads(extract_json(fenced)), {"a": 1})
        truncated = '{\n  "plot": {"width": 10, "height": 8},\n  "rooms": [{"id": "r1"}'
        with self.assertRaises(json.JSONDecodeError):
            json.loads(extract_json(truncated))

    def test_discover_thirty_briefs(self):
        all_briefs = discover_briefs("all", suite_only=True)
        self.assertEqual(len(all_briefs), 30)
        for typo in ("housing", "museum", "mall"):
            self.assertEqual(len(discover_briefs(typo, suite_only=True)), 10)

    def test_retry_transient_only(self):
        calls = {"n": 0}

        def flaky(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] < 2:
                raise RuntimeError("429 rate limit")
            return "ok"

        text, attempts = _call_with_retry(flaky, "p", "m", temperature=0.2, max_tokens=100, max_retries=3)
        self.assertEqual(text, "ok")
        self.assertEqual(attempts, 2)

        bad_calls = {"n": 0}

        def non_transient(*args, **kwargs):
            bad_calls["n"] += 1
            raise RuntimeError("404 NOT_FOUND")

        with self.assertRaises(RuntimeError):
            _call_with_retry(non_transient, "p", "m", temperature=0.2, max_tokens=100, max_retries=3)
        self.assertEqual(bad_calls["n"], 1)

    def test_compute_parse_rates(self):
        good_json = (TESTS_DIR / "good_housing.json").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            m1 = root / "model-a"
            m1.mkdir()
            (m1 / "housing_01_run1.txt").write_text(good_json, encoding="utf-8")
            (m1 / "housing_01_run2.txt").write_text("not json at all", encoding="utf-8")
            (m1 / "housing_01_run3.txt").write_text('{"plot": {"width": 10}}', encoding="utf-8")
            (m1 / "housing_01_run4.txt").write_text("[API_ERROR] timeout\n", encoding="utf-8")

            report = compute_parse_rates(root, out_csv=root / "parse.csv")
            s = report["summary"]["model-a"]
            self.assertEqual(s["total"], 4)
            self.assertEqual(s["valid_json"], 2)
            self.assertEqual(s["valid_schema"], 1)
            self.assertEqual(s["api_error"], 1)
            self.assertAlmostEqual(s["json_rate"], 0.5)
            self.assertAlmostEqual(s["schema_rate"], 0.25)

    def test_baseline_subset_and_prompts(self):
        self.assertEqual(len(BASELINE_BRIEF_IDS), 15)
        for typo in ("housing", "museum", "mall"):
            self.assertEqual(sum(1 for b in BASELINE_BRIEF_IDS if b.startswith(typo)), 5)
        prompt = build_image_prompt(load_brief("housing_01"))
        self.assertIn("10.0m x 8.0m", prompt)
        self.assertNotIn("$schema", prompt)

    def test_baseline_agreement_calculation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            s1 = root / "s1.csv"
            s2 = root / "s2.csv"
            merged = root / "merged.csv"
            report = root / "report.md"

            fields = [
                "brief_id", "typology", "tool", "image_path", "scorer",
                *RUBRIC_CRITERIA, *OBJECTIVE_CHECKLIST, "notes",
            ]
            rows1 = [
                {"brief_id": "housing_01", "typology": "housing", "tool": "img", "image_path": "p1", "scorer": "her",
                 "scale_plausibility": 2, "wall_continuity": 1, "door_circulation_logic": 1,
                 "room_labels_readable_correct": 2, "required_adjacencies_satisfied": 0,
                 "obj_dims_add_up": 0, "obj_no_unlabeled_rooms": 0, "obj_doors_shown": 1,
                 "obj_visible_entrance": 1, "obj_required_rooms_present": 1, "notes": "ok"},
                {"brief_id": "museum_01", "typology": "museum", "tool": "img", "image_path": "p2", "scorer": "her",
                 "scale_plausibility": 1, "wall_continuity": 1, "door_circulation_logic": 0,
                 "room_labels_readable_correct": 2, "required_adjacencies_satisfied": 1,
                 "obj_dims_add_up": 1, "obj_no_unlabeled_rooms": 1, "obj_doors_shown": 0,
                 "obj_visible_entrance": 1, "obj_required_rooms_present": 1, "notes": ""},
            ]
            rows2 = [
                {"brief_id": "housing_01", "typology": "housing", "tool": "img", "image_path": "p1", "scorer": "ruzina",
                 "scale_plausibility": 2, "wall_continuity": 1, "door_circulation_logic": 2,
                 "room_labels_readable_correct": 2, "required_adjacencies_satisfied": 0,
                 "obj_dims_add_up": 0, "obj_no_unlabeled_rooms": 0, "obj_doors_shown": 1,
                 "obj_visible_entrance": 1, "obj_required_rooms_present": 1, "notes": ""},
                {"brief_id": "museum_01", "typology": "museum", "tool": "img", "image_path": "p2", "scorer": "ruzina",
                 "scale_plausibility": 1, "wall_continuity": 0, "door_circulation_logic": 0,
                 "room_labels_readable_correct": 2, "required_adjacencies_satisfied": 1,
                 "obj_dims_add_up": 1, "obj_no_unlabeled_rooms": 1, "obj_doors_shown": 0,
                 "obj_visible_entrance": 1, "obj_required_rooms_present": 1, "notes": ""},
            ]
            for p, rows in ((s1, rows1), (s2, rows2)):
                with open(p, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=fields)
                    w.writeheader()
                    w.writerows(rows)

            res = compute_agreement(s1, s2, merged_out=merged, report_out=report)
            self.assertEqual(res["n_images"], 2)
            self.assertEqual(res["n_paired_ratings"], 10)
            self.assertAlmostEqual(res["exact_agreement"], 0.8)
            self.assertAlmostEqual(res["within_one_agreement"], 1.0)
            self.assertEqual(res["objective_checklist"]["obj_dims_add_up"]["exact_agreement"], 1.0)
            self.assertTrue(merged.exists() and report.exists())

    def test_explicit_museum_briefs_and_tolerance_params(self):
        explicit_ids = discover_briefs("museum", suite_only=True, briefs_dir=ROOT / "briefs" / "explicit")
        self.assertEqual(len(explicit_ids), 10)
        plan = load_plan(TESTS_DIR / "bad_overlap.json")
        strict_res = evaluate_plan(plan, "housing", overlap_tolerance=1e-6)
        loose_res = evaluate_plan(plan, "housing", overlap_tolerance=10.0, area_tolerance=0.5)
        self.assertIn("G2", {v["rule"] for v in strict_res["violations"]})
        self.assertNotIn("G2", {v["rule"] for v in loose_res["violations"]})


if __name__ == "__main__":
    unittest.main()
