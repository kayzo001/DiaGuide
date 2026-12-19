# DiaGuide – evaluation results

**No reviewed graph edges. Hybrid runs measure fallback retrieval.**
**Partial run. Do not compare percentages against a full benchmark.**
Runs: 36. Same LLM per row, temperature 0 (RG 32).

| model | config | n | emergency_recall | emergency_precision | correct_refusals | false_refusals | idk_rate_medquad | with_sources_medquad | language_ok | median_seconds | errors | context_recall_proxy | pending_translation_reviews | graph_failures | answer_seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen2.5:7b | hybrid_guard | 36 | 100% | 100% | 100% | 0% | 100% | 0% | 100% | 0.000 | 0 | 0.854 | 0 | 0 | None |
