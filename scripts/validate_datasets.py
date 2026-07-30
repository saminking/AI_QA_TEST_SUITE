#!/usr/bin/env python3
"""Untuk Validasi IDs, schemas, references, dan NER offsets dalam sample datasets."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "GoldenDataset"
SAMPLE = ROOT / "SampleData"
ERRORS: list[str] = []


def require(condition: bool, message: str) -> None:
    if not condition:
        ERRORS.append(message)


def unique(values: list[str], label: str) -> None:
    duplicates = sorted({value for value in values if values.count(value) > 1})
    require(not duplicates, f"{label} contains duplicate IDs: {duplicates}")


def validate_sentiment() -> None:
    path = GOLDEN / "sentiment_golden.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    require(bool(rows), "Sentiment dataset is empty")
    unique([row["id"] for row in rows], "Sentiment dataset")
    allowed = {"positive", "negative", "neutral"}
    for row in rows:
        require(row["expected_label"] in allowed, f"{row['id']}: invalid sentiment label")
        require(bool(row["text"].strip()), f"{row['id']}: empty golden text")
        require(bool(row["slice"]), f"{row['id']}: missing slice")


def validate_ner() -> None:
    data = json.loads((GOLDEN / "ner_golden.json").read_text(encoding="utf-8"))
    records = data.get("records", [])
    require(data.get("offset_unit") == "unicode_codepoint", "NER offset unit must be explicit")
    unique([record["id"] for record in records], "NER dataset")
    for record in records:
        text = record["text"]
        for entity in record.get("entities", []):
            start, end = entity["start"], entity["end"]
            require(0 <= start < end <= len(text), f"{record['id']}: invalid offset {start}:{end}")
            actual = text[start:end]
            require(
                actual == entity["text"],
                f"{record['id']}: offset {start}:{end} gives {actual!r}, expected {entity['text']!r}",
            )


def validate_rag() -> None:
    data = json.loads((GOLDEN / "rag_eval_golden.json").read_text(encoding="utf-8"))
    documents = data.get("documents", [])
    cases = data.get("cases", [])
    doc_ids = [document["id"] for document in documents]
    case_ids = [case["id"] for case in cases]
    unique(doc_ids, "RAG documents")
    unique(case_ids, "RAG cases")
    known = set(doc_ids)
    for case in cases:
        required = set(case.get("required_evidence_ids", []))
        forbidden = set(case.get("forbidden_evidence_ids", []))
        require(required <= known, f"{case['id']}: unknown required evidence {sorted(required - known)}")
        require(forbidden <= known, f"{case['id']}: unknown forbidden evidence {sorted(forbidden - known)}")
        require(not required & forbidden, f"{case['id']}: evidence cannot be required and forbidden")
        if not case.get("answerable"):
            require(not required, f"{case['id']}: unanswerable case cannot require evidence")


def validate_sample_data() -> None:
    json.loads((SAMPLE / "invalid_payloads.json").read_text(encoding="utf-8"))
    json.loads((SAMPLE / "sna_sample_conversations.json").read_text(encoding="utf-8"))
    raw_ids = []
    for line_number, line in enumerate((SAMPLE / "raw_text_edge_cases.jsonl").read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            raw_ids.append(record["id"])
        except Exception as exc:
            ERRORS.append(f"raw_text_edge_cases.jsonl line {line_number}: {exc}")
    unique(raw_ids, "Raw text sample data")


def main() -> int:
    validate_sentiment()
    validate_ner()
    validate_rag()
    validate_sample_data()
    if ERRORS:
        print("Dataset validation FAILED")
        for error in ERRORS:
            print(f"- {error}")
        return 1
    print("Dataset validation PASSED")
    print("- Sentiment CSV: schema, labels, and IDs valid")
    print("- NER JSON: entity offsets reconstruct exact text")
    print("- RAG JSON: document references and case IDs valid")
    print("- Sample JSON/JSONL: parseable and IDs unique")
    return 0


if __name__ == "__main__":
    sys.exit(main())
