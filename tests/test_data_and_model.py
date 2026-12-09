"""Paso 2 (calidad de datos) y paso 4 (validación del modelo) del proceso de testeo."""
import csv
import json
from collections import Counter

import pytest

from app.model import Predictor
from app.policy import ACTIONS, ROOT, all_hands, policy, reference


@pytest.fixture(scope="module")
def rows():
    with (ROOT / "data/dataset.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_dataset_schema_and_volume(rows):
    assert list(rows[0]) == ["scenario", "hand", "action", "split"]
    assert len(rows) == 169 * len(policy()["scenarios"]) == 1014


def test_dataset_has_no_nulls_duplicates_or_unknown_values(rows):
    assert all(all(value for value in row.values()) for row in rows)
    assert len({(r["scenario"], r["hand"]) for r in rows}) == len(rows)
    assert {r["scenario"] for r in rows} == set(policy()["scenarios"])
    assert {r["hand"] for r in rows} == set(all_hands())
    assert {r["action"] for r in rows} <= set(ACTIONS)
    assert {r["split"] for r in rows} == {"train", "validation", "test"}


def test_labels_match_the_versioned_policy(rows):
    # La etiqueta de cada fila debe reproducirse desde policy.json (sin deriva de datos).
    assert all(reference(r["scenario"], r["hand"]) == r["action"] for r in rows)


def test_split_sizes_and_class_coverage(rows):
    sizes = Counter(r["split"] for r in rows)
    assert sizes == {"train": 708, "validation": 150, "test": 156}
    for split in sizes:
        assert {r["action"] for r in rows if r["split"] == split} == set(ACTIONS)


def test_model_beats_baseline_on_held_out_test():
    metrics = json.loads((ROOT / "artifacts/metrics.json").read_text())
    assert metrics["accuracy"] > metrics["baseline_accuracy"]
    assert metrics["macro_f1"] >= 0.85 > metrics["baseline_macro_f1"]
    assert metrics["raw_illegal_actions"] == 0


def test_model_artifact_integrity_and_version():
    metadata = json.loads((ROOT / "artifacts/metadata.json").read_text())
    model = Predictor()  # verifica el SHA-256 de los pesos al cargar
    assert model.metadata["version"] == metadata["version"] == "preflop-" + metadata["weights_sha256"][:10]


def test_model_never_returns_call_outside_bb_defense():
    model = Predictor()
    for scenario in policy()["scenarios"]:
        if scenario == "bb_vs_btn":
            continue
        assert all(model.predict(scenario, hand)["action"] != "call" for hand in all_hands())
