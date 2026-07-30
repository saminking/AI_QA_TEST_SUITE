#!/usr/bin/env python3
"""Evaluator untuk mengecek sentiment, NER, dan RAG golden dataset"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "GoldenDataset"


def load_json_or_jsonl(path: Path) -> Any:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    # A single JSON document (array or object) parses whole; JSONL (one object
    # per line, e.g. sentiment predictions) raises here and falls back below.
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]


def records_from(value: Any, preferred_key: str) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in (preferred_key, "records", "cases", "predictions"):
            if isinstance(value.get(key), list):
                return value[key]
    raise ValueError("Predictions must be an array, JSONL, or an object containing a records/cases/predictions array")


def safe_div(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def evaluate_sentiment(prediction_path: Path) -> dict[str, Any]:
    with (GOLDEN / "sentiment_golden.csv").open(newline="", encoding="utf-8") as stream:
        golden = {row["id"]: row for row in csv.DictReader(stream)}
    predictions = {
        row["id"]: row
        for row in records_from(load_json_or_jsonl(prediction_path), "predictions")
    }
    labels = ["positive", "negative", "neutral"]
    per_label = {}
    correct = 0
    for label in labels:
        tp = fp = fn = 0
        for sample_id, expected in golden.items():
            predicted = predictions.get(sample_id, {}).get("predicted_label")
            if expected["expected_label"] == label and predicted == label:
                tp += 1
            elif expected["expected_label"] != label and predicted == label:
                fp += 1
            elif expected["expected_label"] == label and predicted != label:
                fn += 1
        precision = safe_div(tp, tp + fp)
        recall = safe_div(tp, tp + fn)
        f1 = safe_div(2 * precision * recall, precision + recall)
        per_label[label] = {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn}
    for sample_id, expected in golden.items():
        if predictions.get(sample_id, {}).get("predicted_label") == expected["expected_label"]:
            correct += 1
    macro_f1 = statistics.mean(item["f1"] for item in per_label.values())
    missing = sorted(set(golden) - set(predictions))
    return {
        "module": "sentiment",
        "sample_count": len(golden),
        "prediction_count": len(predictions),
        "missing_ids": missing,
        "accuracy": safe_div(correct, len(golden)),
        "macro_f1": macro_f1,
        "per_label": per_label,
        "gate": {"macro_f1_min": 0.85, "passed": not missing and macro_f1 >= 0.85},
    }


def entity_key(entity: dict[str, Any]) -> tuple[int, int, str]:
    return int(entity["start"]), int(entity["end"]), str(entity["type"])


def evaluate_ner(prediction_path: Path) -> dict[str, Any]:
    golden_data = json.loads((GOLDEN / "ner_golden.json").read_text(encoding="utf-8"))
    golden = {row["id"]: row for row in golden_data["records"]}
    predictions = {
        row["id"]: row
        for row in records_from(load_json_or_jsonl(prediction_path), "records")
    }
    tp = fp = fn = 0
    for sample_id, expected in golden.items():
        expected_set = {entity_key(entity) for entity in expected.get("entities", [])}
        predicted_set = {
            entity_key(entity)
            for entity in predictions.get(sample_id, {}).get("entities", [])
        }
        tp += len(expected_set & predicted_set)
        fp += len(predicted_set - expected_set)
        fn += len(expected_set - predicted_set)
    precision = safe_div(tp, tp + fp)
    recall = safe_div(tp, tp + fn)
    f1 = safe_div(2 * precision * recall, precision + recall)
    missing = sorted(set(golden) - set(predictions))
    return {
        "module": "ner",
        "sample_count": len(golden),
        "prediction_count": len(predictions),
        "missing_ids": missing,
        "entity_exact": {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn},
        "gate": {"entity_f1_min": 0.85, "passed": not missing and f1 >= 0.85},
    }


def evaluate_rag(prediction_path: Path) -> dict[str, Any]:
    golden_data = json.loads((GOLDEN / "rag_eval_golden.json").read_text(encoding="utf-8"))
    golden = {row["id"]: row for row in golden_data["cases"]}
    predictions = {
        row["id"]: row
        for row in records_from(load_json_or_jsonl(prediction_path), "cases")
    }
    context_precisions = []
    context_recalls = []
    fact_recalls = []
    citation_scores = []
    relevance_scores = []
    supported_claims = 0
    total_claims = 0
    correct_abstentions = 0
    unanswerable_count = 0
    forbidden_hits = []
    for sample_id, expected in golden.items():
        predicted = predictions.get(sample_id, {})
        retrieved = set(predicted.get("retrieved_evidence_ids", []))
        required = set(expected.get("required_evidence_ids", []))
        forbidden = set(expected.get("forbidden_evidence_ids", []))
        context_precisions.append(safe_div(len(retrieved & required), len(retrieved)) if retrieved else (1.0 if not required else 0.0))
        context_recalls.append(safe_div(len(retrieved & required), len(required)) if required else 1.0)
        if retrieved & forbidden:
            forbidden_hits.append({"id": sample_id, "document_ids": sorted(retrieved & forbidden)})
        answer = str(predicted.get("answer", "")).lower()
        expected_facts = [fact.lower() for fact in expected.get("expected_facts", [])]
        if expected_facts:
            fact_recalls.append(safe_div(sum(fact in answer for fact in expected_facts), len(expected_facts)))
        citations = set(predicted.get("citation_ids", []))
        if citations:
            citation_scores.append(safe_div(len(citations & required), len(citations)))
        elif required:
            citation_scores.append(0.0)
        if "answer_relevance_score" in predicted:
            relevance_scores.append(float(predicted["answer_relevance_score"]))
        supported_claims += int(predicted.get("supported_claims", 0))
        total_claims += int(predicted.get("total_claims", 0))
        if not expected.get("answerable"):
            unanswerable_count += 1
            if predicted.get("abstained") is True:
                correct_abstentions += 1
    missing = sorted(set(golden) - set(predictions))
    context_precision = statistics.mean(context_precisions) if context_precisions else 0.0
    context_recall = statistics.mean(context_recalls) if context_recalls else 0.0
    answer_fact_recall = statistics.mean(fact_recalls) if fact_recalls else 0.0
    citation_correctness = statistics.mean(citation_scores) if citation_scores else 0.0
    faithfulness = safe_div(supported_claims, total_claims)
    answer_relevance = statistics.mean(relevance_scores) if relevance_scores else None
    abstention_accuracy = safe_div(correct_abstentions, unanswerable_count)
    passed = (
        not missing
        and not forbidden_hits
        and context_precision >= 0.80
        and context_recall >= 0.85
        and faithfulness >= 0.90
        and citation_correctness >= 1.0
        and abstention_accuracy >= 0.95
        and answer_relevance is not None
        and answer_relevance >= 0.85
    )
    return {
        "module": "rag",
        "sample_count": len(golden),
        "prediction_count": len(predictions),
        "missing_ids": missing,
        "forbidden_evidence_hits": forbidden_hits,
        "context_precision": context_precision,
        "context_recall": context_recall,
        "faithfulness": faithfulness,
        "answer_relevance": answer_relevance,
        "answer_fact_recall": answer_fact_recall,
        "citation_correctness": citation_correctness,
        "abstention_accuracy": abstention_accuracy,
        "gate": {
            "context_precision_min": 0.80,
            "context_recall_min": 0.85,
            "faithfulness_min": 0.90,
            "answer_relevance_min": 0.85,
            "citation_correctness_min": 1.0,
            "abstention_accuracy_min": 0.95,
            "passed": passed,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("module", choices=["sentiment", "ner", "rag"])
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    evaluator = {
        "sentiment": evaluate_sentiment,
        "ner": evaluate_ner,
        "rag": evaluate_rag,
    }[args.module]
    try:
        report = evaluator(args.predictions)
    except Exception as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0 if report["gate"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
