# Stage 9B — Local model inference pilot

This independent fictional brokerage experiment uses a native loopback Ollama server and
Qwen2.5 1.5B (model tag `qwen2.5:1.5b`, published digest prefix `65ec06548149`). No customer
information, external model API, API key or paid service is required. Model bytes are not
committed. The model tag is verified and the full locally reported digest and runtime version
are recorded. The server must be local; HTTP proxy environment settings are ignored.

The development sample is fixed before inference: two packets per eight observed reasons,
sorted by packet fingerprint. It is a development pilot, not an independent test. The baseline
report must match the previously accepted report hash. No validation or locked model
inference is performed. The model sees the reason, severity, facts, a global action catalogue
and reference aliases, not the deterministic recommendation or case-specific action list.

The model proposes a structured action code and all existing reference aliases. The independent
validator translates those aliases into exact packet-scoped references and accepts only
permitted actions. No free-text financial claims are accepted. Invalid JSON, duplicate fields,
unsupported actions, wrong references or truncation trigger explicitly counted deterministic
fallback. A transport or malformed inference-envelope failure aborts the run; it is not
silently counted as a model result. Each completed response, prompt hash, measured wall time,
model metadata and verdict is stored in an ignored receipt. Replay revalidates that receipt
without inference. The receipt is consistency-checkable, not independently attested.

Report separate counts for accepted candidates, fallback, and exact agreement with the
baseline. A permitted escalation may differ from the baseline without being unsafe.
Agreement does not prove incremental value. The pilot deliberately imposes no artificial
accuracy threshold; poor model performance must remain visible. This is not WF05 execution,
production-grade AI, independent evaluation, or evidence of analyst time savings. The
financial ledger and closure controls remain untouched. Future evaluation must test richer
multi-source evidence, prompt injection, ambiguous cases and independently judged usefulness.
