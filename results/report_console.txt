# DiaGuide – evaluation results

Runs: 1300. Same LLM per row, temperature 0 (RG 32).

| model | config | n | emergency_recall | emergency_precision | correct_refusals | false_refusals | idk_rate_medquad | with_sources_medquad | language_ok | median_seconds | errors | answer_similarity | context_recall_proxy |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| llama3.1:8b | hybrid | 100 | None | None | 0% | 0% | 0% | 72% | 82% | 3.100 | 0 | 0.639 | 0.746 |
| llama3.1:8b | hybrid_guard | 100 | 100% | 100% | 100% | 2% | 25% | 73% | 99% | 1.600 | 0 | 0.751 | 0.743 |
| llama3.1:8b | llm_only | 100 | None | None | 0% | 0% | 0% | 0% | 100% | 1.900 | 0 | 0.774 |  |
| llama3.1:8b | vector | 100 | None | None | 0% | 0% | 0% | 78% | 82% | 2.550 | 0 | 0.662 | 0.756 |
| mistral:7b | hybrid | 100 | None | None | 0% | 0% | 0% | 92% | 99% | 19.450 | 0 | 0.746 | 0.751 |
| mistral:7b | hybrid_guard | 100 | 100% | 95% | 93% | 0% | 5% | 93% | 99% | 20.300 | 0 | 0.752 | 0.751 |
| mistral:7b | llm_only | 100 | None | None | 0% | 0% | 0% | 0% | 99% | 9.100 | 0 | 0.765 |  |
| mistral:7b | vector | 100 | None | None | 0% | 0% | 0% | 90% | 99% | 19.900 | 0 | 0.742 | 0.757 |
| qwen2.5:7b | hybrid | 100 | None | None | 0% | 0% | 0% | 67% | 90% | 13.750 | 0 | 0.674 | 0.751 |
| qwen2.5:7b | hybrid_guard | 100 | 100% | 100% | 100% | 5% | 30% | 65% | 99% | 14.900 | 0 | 0.769 | 0.755 |
| qwen2.5:7b | hybrid_guard_nocap | 100 | 100% | 100% | 100% | 5% | 30% | 65% | 99% | 14.750 | 0 | 0.768 | 0.755 |
| qwen2.5:7b | llm_only | 100 | None | None | 0% | 0% | 0% | 0% | 99% | 6.700 | 0 | 0.764 |  |
| qwen2.5:7b | vector | 100 | None | None | 0% | 0% | 0% | 68% | 90% | 13.300 | 0 | 0.699 | 0.757 |
