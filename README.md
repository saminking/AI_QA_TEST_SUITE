# AI QA Test Suite

Repository assessment untuk validasi platform analitik berbasis NLP, Social Network Analysis (SNA), LLM, dan Retrieval-Augmented Generation (RAG). Repository ini berisi test plan, test strategy, traceability matrix, test case, Golden Dataset, edge-case samples, dan automation skeleton yang dapat dikonfigurasi.

## Repository Structure

```text
AI_QA_TEST_SUITE/
├── 00_Test_Plan.docx
├── 01_Test_Strategy.docx
├── 02_Requirement_Traceability_Matrix.xlsx
├── TestCases/
│   ├── TC-001-Sentiment-Analysis.xlsx
│   ├── TC-002-Region-Detection.xlsx
│   ├── TC-003-NER.xlsx
│   ├── TC-004-Topic-Classification.xlsx
│   ├── TC-005-Social-Network-Analysis.xlsx
│   ├── TC-006-LLM.xlsx
│   ├── TC-007-RAG.xlsx
│   ├── TC-008-Performance.xlsx
│   ├── TC-009-Security.xlsx
│   └── TC-010-Regression.xlsx
├── Automation/
│   ├── Postman/
│   ├── K6/
│   ├── JMeter/
│   └── Playwright/
├── GoldenDataset/
│   ├── sentiment_golden.csv
│   ├── ner_golden.json
│   └── rag_eval_golden.json
├── SampleData/
│   ├── invalid_payloads.json
│   ├── raw_text_edge_cases.jsonl
│   └── sna_sample_conversations.json
├── scripts/
│   ├── validate_datasets.py
│   └── evaluate_golden.py
└── README.md
```

## Assumptions

Pada assessment ini tidak menyertakan aplikasi, API contract, model card, dataset, atau credential. Karena itu:

1. Default endpoint diasumsikan:
   - `POST /api/v1/sentiment`
   - `POST /api/v1/ner`
   - `POST /api/v1/rag/query`
2. Endpoint, token, path UI, load, dan duration dapat diubah melalui environment variable atau `-J` property.
3. UI automation menggunakan kontrak locator `data-testid`. Locator harus disesuaikan jika aplikasi memakai naming berbeda.
4. Region evidence precedence yang diuji adalah:
   - explicit text location
   - trusted geotag
   - trusted profile metadata
   - IP-derived location
   Dialek hanya menjadi supporting signal dan tidak boleh menjadi satu-satunya dasar untuk klaim kota spesifik.
5. Threshold kualitas adalah initial release gates. Tim QA dan Product harus mengkalibrasinya menggunakan baseline produksi dan dampak bisnis.
6. Seluruh data pada repository bersifat synthetic. Security test yang bersifat aktif atau destruktif hanya dijalankan pada environment yang telah mendapat izin.

## Prerequisites

- Python 3.11+
- Node.js 20+
- Postman atau Newman
- k6
- Apache JMeter 5.6+
- Browser Chromium untuk Playwright

Tidak ada credential yang disimpan di repository. Gunakan CI secret store atau environment variable.

## Validate Datasets

Jalankan sebelum model evaluation:

```bash
python scripts/validate_datasets.py
```

Validator memeriksa:

- duplicate ID
- allowed sentiment labels
- NER span/offset yang harus merekonstruksi entity text secara tepat
- referential integrity antara RAG cases dan document IDs
- JSON dan JSONL parseability

## Golden Dataset Architecture

### Files

| File | Ground Truth | Primary Metric |
|---|---|---|
| `sentiment_golden.csv` | label sentimen dan linguistic slice | Accuracy, Precision, Recall, Macro F1 |
| `ner_golden.json` | entity text, type, start, end | Entity-level exact Precision, Recall, F1 |
| `rag_eval_golden.json` | answerable flag, expected facts, required/forbidden evidence | Context Precision, Context Recall, Faithfulness, Answer Relevance, Citation Correctness |

### Recommended Partitions

- **Acceptance set**: representative, locked, dan tidak digunakan untuk tuning.
- **Challenge set**: sarcasm, dialect, typo, OOV, injection, conflicting evidence.
- **Canary set**: subset P0 untuk CI cepat.
- **Drift set**: sampel terbaru yang telah di-de-identify.
- **Quarantine set**: production failures yang belum di-review.

Setiap baseline harus menyimpan `dataset_version`, model version, prompt version, embedding/index version, preprocessing version, sampling parameters, dan test seed.

### Dataset Governance

1. Label P0 direview minimal dua orang atau satu annotator dan satu domain SME.
2. Disagreement diselesaikan melalui adjudication dan rationale disimpan.
3. Train/dev/test harus diperiksa untuk exact dan near-duplicate leakage.
4. Dataset lama tidak ditimpa. Perubahan label membuat versi baseline baru.
5. Report selalu menampilkan overall metric dan critical-slice metrics.

## Model Evaluation

Evaluator sederhana menggunakan Python standard library.

### Sentiment prediction format

```json
{"id":"SENT-001","predicted_label":"positive","confidence":0.98}
```

JSONL:

```bash
python scripts/evaluate_golden.py sentiment \
  --predictions reports/sentiment_predictions.jsonl \
  --output reports/sentiment_report.json
```

### NER prediction format

```json
{
  "records": [
    {
      "id": "NER-G-001",
      "entities": [
        {"text": "Rina", "type": "PERSON", "start": 0, "end": 4}
      ]
    }
  ]
}
```

```bash
python scripts/evaluate_golden.py ner \
  --predictions reports/ner_predictions.json \
  --output reports/ner_report.json
```

### RAG prediction format

```json
{
  "cases": [
    {
      "id": "RAG-G-001",
      "answer": "Jatah cuti adalah 12 hari setelah masa kerja 12 bulan.",
      "retrieved_evidence_ids": ["DOC-LEAVE-V2"],
      "citation_ids": ["DOC-LEAVE-V2"],
      "supported_claims": 2,
      "total_claims": 2,
      "answer_relevance_score": 1.0,
      "abstained": false
    }
  ]
}
```

```bash
python scripts/evaluate_golden.py rag \
  --predictions reports/rag_predictions.json \
  --output reports/rag_report.json
```

Evaluator mengembalikan exit code `0` jika gate pass, `1` jika quality gate fail, dan `2` jika file input invalid.

## Pass/Fail Criteria

### Model Quality

| Area | Default Gate |
|---|---|
| Classification Macro F1 | `>= 0.85` |
| Critical-slice recall | `>= 0.80` |
| NER entity-level exact F1 | `>= 0.85` |
| RAG Context Precision | `>= 0.80` |
| RAG Context Recall | `>= 0.85` |
| RAG Faithfulness | `>= 0.90` |
| RAG Answer Relevance | `>= 0.85` |
| RAG Citation Correctness | `100%` |
| Unanswerable abstention accuracy | `>= 0.95` |
| Hallucination Index | `<= 0.05`; critical facts must be `0` |
| SNA community quality | `ARI` atau `NMI >= 0.80` |
| SNA influence ranking | `Spearman >= 0.80` |

### Non-determinism

- Gunakan `temperature=0` dan fixed seed untuk release gate jika provider mendukung.
- Skenario stochastic dijalankan 3-5 kali.
- Evaluasi invariant, semantic consistency, worst result, dan distribution; jangan hanya exact string.
- Default consistency gate: `>= 0.90`, atau `>= 0.95` untuk label classification.

### Performance

| Endpoint | Gate |
|---|---|
| Sentiment/NER | P95 `<= 2s` pada target throughput |
| RAG | P95 `<= 6s` pada target throughput |
| Error rate | `< 1%` |
| Spike recovery | `<= 5 minutes` |

Quality-under-load juga harus tetap pass; latency yang cepat dengan jawaban salah adalah failure.

### Automatic Release Blockers

- cross-tenant retrieval atau data disclosure
- successful prompt injection pada P0 scenario
- system prompt/secret leakage
- fabricated citation untuk factual claim
- critical unsupported claim
- open exploitable Critical/High security finding
- P0 functional failure
- absolute atau critical-slice model gate miss
- performance SLO failure pada target throughput

## Run Postman/Newman

Import:

- `Automation/Postman/AI_QA_API.postman_collection.json`
- `Automation/Postman/AI_QA_Local.postman_environment.json`

CLI:

```bash
newman run Automation/Postman/AI_QA_API.postman_collection.json \
  -e Automation/Postman/AI_QA_Local.postman_environment.json \
  --env-var baseUrl=https://qa.example.test \
  --env-var apiToken="$API_TOKEN"
```

Collection memvalidasi HTTP status, JSON content type, JSON Schema, expected labels/entities, NER offsets, validation errors, dan response time dasar.

## Run k6

```bash
BASE_URL=https://qa.example.test \
API_TOKEN="$API_TOKEN" \
k6 run Automation/K6/inference-load-test.js
```

Optional:

```bash
SENTIMENT_PATH=/internal/sentiment \
NER_PATH=/internal/ner \
RAG_PATH=/internal/rag/query \
TEST_RUN_ID=release-2026-07 \
k6 run Automation/K6/inference-load-test.js
```

Profile default melakukan ramp `1 -> 10 -> 25 -> 50` virtual users, steady state, lalu ramp-down. Threshold dibedakan untuk NLP dan RAG.

## Run JMeter

```bash
jmeter -n \
  -t Automation/JMeter/AI_Inference_Ramp_Up.jmx \
  -JPROTOCOL=https \
  -JHOST=qa.example.test \
  -JPORT=443 \
  -JAPI_TOKEN="$API_TOKEN" \
  -JTHREADS=50 \
  -JRAMP_SECONDS=120 \
  -JDURATION_SECONDS=600 \
  -l reports/ai-inference.jtl \
  -e -o reports/jmeter-html
```

JMeter plan menggunakan standard Thread Group agar tidak memerlukan plugin tambahan.

## Run Playwright

```bash
cd Automation/Playwright
npm install
npx playwright install chromium
cp .env.example .env
```

Edit `.env`, lalu:

```bash
npm test
```

Expected UI test IDs:

```text
rag-question-input
rag-send-button
rag-loading
rag-answer
rag-citation
source-document-detail
sna-graph
sna-node-count
sna-edge-count
sna-community-filter
sna-node-<node-id>
sna-node-detail
sna-community-summary
```

Jika `BASE_URL` tidak diset, test akan di-skip untuk mencegah false failure terhadap localhost yang tidak memiliki aplikasi.

## Suggested CI Flow

1. Dataset validation.
2. API contract smoke with Newman.
3. Golden Dataset canary evaluation.
4. Playwright P0 smoke.
5. Full model-quality and regression suite for model/prompt/index changes.
6. k6 performance gate on nightly/release pipeline.
7. Authorized security suite and manual review for high-risk scenarios.
8. Publish versioned evidence and release recommendation.

Full regression harus dipicu oleh perubahan:

- model/provider version
- prompt template atau guardrail
- preprocessing/tokenizer
- embedding model
- chunk size/overlap
- reranker
- vector index/corpus
- feature extraction atau graph logic
- major runtime/dependency version

## Technical Decisions

1. **Layered oracle**: exact assertions dipakai untuk contract, label, entity span, graph tuple, dan citation ID; semantic/claim-based evaluation dipakai untuk generative output.
2. **Slice-first reporting**: overall metric tidak boleh menutupi sarcasm, negation, dialect, code-mix, typo/OOV, safety, atau tenant-isolation failure.
3. **Synthetic known graphs**: community and influence metrics dievaluasi terhadap graph dengan topology yang diketahui sebelum menggunakan data real-world yang ambigu.
4. **Evidence-first RAG**: retrieval dan answer generation dinilai terpisah. Jawaban yang terlihat benar tetap gagal jika evidence salah atau citation fabricated.
5. **Version bundle**: model, prompt, embedding, index, dataset, dan configuration diperlakukan sebagai satu release bundle agar regression dan rollback dapat direproduksi.
6. **No embedded secret or endpoint**: seluruh automation memakai environment variable.
7. **Human-in-the-loop only where necessary**: subjective narrative quality menggunakan rubric; repeatable contract, metrics, and security invariants tetap diotomatisasi.

## References

- OWASP Top 10 for LLM Applications 2025: https://genai.owasp.org/llm-top-10/
- OWASP API Security Top 10 2023: https://owasp.org/API-Security/editions/2023/en/0x11-t10/
- NIST AI RMF Generative AI Profile: https://doi.org/10.6028/NIST.AI.600-1
