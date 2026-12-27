# K8s Cross-Service Attack Testbed Dataset (v1.0)

Labelled telemetry from a Kubernetes microservice testbed: distributed traces, Kubernetes audit events and egress records, with one-minute windows labelled as normal operation, benign change (load spikes, rolling deployments, operator secret reads) or one of three cross-service attacks (lateral movement, service-account token misuse, data exfiltration).

Companion data for the paper *"Trustworthy by Design: An Explainable, Autonomy-Bounded LLM Framework for Cross-Service Attack Detection in Kubernetes Microservices"* (ISDIA 2027, submitted).

## Testbed

- Single-node Minikube cluster; four Spring Boot (Java 21) services: frontend, auth, order, payment; PostgreSQL 16 as the database with 200,000 synthetic records (~40 MB). No real user data.
- Normal call graph: frontend→auth, frontend→order, order→payment, order→db, payment→db, auth→db; payment calls an external payment gateway.
- Deliberate weaknesses: the order service account may read secrets/configmaps; order exposes a debug export endpoint.
- Telemetry: OpenTelemetry Java agent (100% sampling) → collector file exporter; API-server audit log at Metadata level for secrets, configmaps, service accounts and deployments in namespace `shop`; nginx access logs of two simulated external hosts (`pay-gateway`, attacker `sink`); pod-IP snapshots every 10 s.
- Background load: k6, ~10 requests/s with a ±35% sinusoidal swing (2-hour period), 2% invalid tokens.

## Campaign (4 Nov 2026, UTC+8)

- 05:48 start; 40 minutes attack-free (training windows); then scheduled events in shuffled order, each in its own minute-aligned window followed by clean windows.
- 85 events were scheduled. The load generator stopped at 10:48:14 (UTC+8), so **only windows before 10:48:00 are used** (65 events). Raw files contain the later events too; `windows.jsonl` is already cut.

| Split | Class | Windows |
| --- | --- | --- |
| train | normal | 38 |
| test | normal (incl. 8 operator secret reads) | 203 |
| test | load_spike | 10 |
| test | rolling_deploy | 11 |
| test | lateral | 13 |
| test | token_misuse | 11 |
| test | exfil | 12 |

## Files

| File | Content |
| --- | --- |
| `windows.jsonl` | One JSON object per 60 s window: `window` (epoch s), `phase` (train/test), `kind`, `variant`, `gt` (ground-truth evidence ids), `edges` (service-call edges with req/bytes/err), `egress`, `audit` |
| `labels.csv` | `window_start, class, gt_evidence, variant` for every scheduled event |
| `campaign.json`, `campaign_end.json` | Campaign start, end of training phase, end |
| `evidence_testbed.jsonl` | Evidence items extracted per test window by the framework's evidence layer |
| `results_testbed.json` | Results of the baselines and the framework (no LLM) on this dataset |
| `raw/traces.jsonl.gz` | OTLP JSON spans (OpenTelemetry collector file exporter) |
| `raw/apiserver.log.gz` | kube-apiserver output; audit events are the JSON lines |
| `raw/egress_pay.log.gz`, `raw/egress_sink.log.gz` | nginx JSON access logs of the external hosts |
| `raw/pods.log.gz` | `<epoch> <namespace> <pod> <ip> <app>` snapshots |
| `testbed-code.zip` | Kubernetes manifests, application, scenario scripts, converter, evaluation code, synthetic generator |
| `llm_results_testbed_run{1,2,3}.json` | LLM-reasoner summary metrics on this dataset, three repeated runs |
| `llm_verdicts_testbed_run{1,2,3}.jsonl` | Per-window LLM output: verdict, attack type, confidence, cited evidence ids, explanation, and the autonomy-gate tier, risk and proposed action |
| `evidence_seed{2027..2031}.jsonl` | Evidence items of the synthetic dataset (5 seeds), the input to the LLM reasoner |
| `results_seed{2027..2031}.json` | Baseline and framework (no LLM) results on the synthetic dataset |
| `llm_results_seed{2027..2031}.json`, `llm_verdicts_seed{2027..2031}.jsonl` | LLM-reasoner results and per-window outputs on the synthetic dataset |

## LLM runs

- Model: Claude Sonnet 5.5 (`claude-sonnet-5-5`) through the Anthropic API, 4 Nov 2026.
- Sampling parameters cannot be set for this model (API version 2026-10-21 removed `temperature`), so runs are not deterministic; the testbed was run three times.
- 879 calls in total (747 synthetic, 3 × 44 testbed): 384,097 input and 205,798 output tokens.
- The prompt is in `eval/llm_reasoner.py` inside `testbed-code.zip`.

## Reproduce

```bash
unzip testbed-code.zip -d code && cd code
python3 convert/to_windows.py <dir with the raw files and labels> --end 2026-11-04T02:48:00Z
python3 eval/evaluate_testbed.py <dir>/windows.jsonl
# synthetic dataset (5 seeds)
cd eval && for s in 2027 2028 2029 2030 2031; do python3 synth_k8s_attacks.py $s; done
# LLM reasoner (needs an API key; results will vary slightly between runs)
python3 llm_reasoner.py ../windows-dir/evidence_testbed.jsonl anthropic claude-sonnet-5-5 1
python3 llm_reasoner.py 2027 anthropic claude-sonnet-5-5
```

## Licence

Data: CC BY 4.0. Code: MIT.

## Citation

Please cite the Zenodo record (DOI on this page) and the paper above.
