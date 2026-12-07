# Benchmark Pipeline

## Reproducibility checklist

This pipeline regenerates the committed Online Boutique benchmark comparison from repository inputs. It does not define new scenarios, change oracle definitions, or alter benchmark scoring.

This pipeline is not a vendor head-to-head evaluation. It does not run or model any third-party proprietary test-selection product. The History + Code Change method is a strong transparent baseline for static history/code-change-aware selection; Quantik Mind is evaluated for the additional runtime-risk signal it contributes.

External reviewers should have:

- PowerShell for `.ps1` orchestration.
- Python for selector, evaluator, oracle-checker, and validation scripts.
- Docker Compose for the benchmark-owned proxy, Prometheus, and traffic/helper containers.
- A pinned upstream Online Boutique checkout deployed through Skaffold or equivalent Kubernetes commands.
- `kubectl` access to expose the upstream frontend to the host.
- Quantik Mind CLI/API access with `QMIND_API_URL`, `QMIND_API_KEY`, and `QMIND_PROJECT_ID` for normal live QMind regeneration.

Product onboarding is not part of this pipeline, except for obtaining the project and API credentials required by the benchmark scripts. General onboarding instructions belong in the Quantik Mind product repository or product documentation.

Key outputs are written to:

- `benchmark-results/final-comparison/final-comparison.json`
- `docs/final-benchmark-comparison.md`
- `benchmark-results/final-comparison/*-selection.json`
- `benchmark-results/final-comparison/*-evaluation.json`
- `benchmark-results/qmind-selections/qmind-selection-ob-001.json` through `qmind-selection-ob-007.json`
- `benchmark-runs/baseline-validation/` when baseline validation is run

## QMind CLI reproducibility

Run these scripts from the repository root after copying `.env.example` to `.env` and filling in `QMIND_API_URL`, `QMIND_API_KEY`, and `QMIND_PROJECT_ID`.

```powershell
.\benchmark-pipeline\setup-qmind.ps1
.\benchmark-pipeline\sync-library.ps1
.\benchmark-pipeline\import-history.ps1
.\benchmark-pipeline\configure-observability.ps1
.\benchmark-pipeline\generate-final-comparison.ps1
```

`setup-qmind.ps1` loads your local `.env` and passes the key to `qmind init`
through the process environment. The supported CLI stores credentials outside
the repository configuration. `qmind.yaml`, `.env`, `.qmind/` and `qmind-home/`
are ignored. `-SkipInit` copies a non-functional template only; the CLI does not
interpolate YAML placeholders. Offline recalculation with
`-UseExistingQMindSelections` needs no initialization or credentials.

`sync-library.ps1` syncs `qmind-test-library/online-boutique-playwright-51.json` and validates that it contains the expected 52 tests before invoking the CLI.

`import-history.ps1` uses the existing synthetic history generators:

- `generate-synthetic-history-junit.py`
- `generate-targeted-entanglement-history.py`
- `generate-entangled-history-json.py`

It then attempts `qmind history import --file <artifact>`. If your installed CLI exposes history import through a different command, run `import-history.ps1 -GenerateOnly` and import the generated XML/JSON artifacts from `benchmark-runs/qmind-online-boutique/` manually.

`configure-observability.ps1` applies `qmind-config/observability-online-boutique.example.yaml` with Prometheus and runs `qmind observability status`.

`generate-final-comparison.ps1` is the main benchmark entry point. In normal mode it invokes `run-qmind-subset.ps1` once per benchmark case, derives changed files from `benchmark-pipeline/scenarios.json`, writes per-case QMind selections, evaluates every method against the matching case oracle, and regenerates the final comparison artifacts.

OB-006 has an additional publication gate. The generator requires tracked runtime evidence under `benchmark-results/runtime-evidence/ob-006/`, material productcatalogservice and frontend runtime movement, and an OB-006 QMind selection that is not substantively identical to OB-005. OB-007 is conditionally included when `benchmark-results/runtime-evidence/ob-007/evidence-manifest.json` exists and passes validation. If those checks fail, the generator refuses to publish the headline comparison.

Use `-UseExistingQMindSelections` to verify the committed comparison from the seven canonical per-case QMind selection artifacts under `benchmark-results/qmind-selections/` without contacting QMind. This mode still enforces the OB-006 and OB-007 runtime-evidence gates.

`run-qmind-subset.ps1` can also be run directly for debugging a single QMind changed-files subset:

```powershell
.\benchmark-pipeline\run-qmind-subset.ps1 -BenchmarkCase OB-001 -SelectionOutput benchmark-results/qmind-selections/qmind-selection-ob-001.json
.\benchmark-pipeline\run-qmind-subset.ps1 -BenchmarkCase OB-002 -SelectionOutput benchmark-results/qmind-selections/qmind-selection-ob-002.json
.\benchmark-pipeline\run-qmind-subset.ps1 -BenchmarkCase OB-003 -SelectionOutput benchmark-results/qmind-selections/qmind-selection-ob-003.json
.\benchmark-pipeline\run-qmind-subset.ps1 -BenchmarkCase OB-004 -SelectionOutput benchmark-results/qmind-selections/qmind-selection-ob-004.json
.\benchmark-pipeline\run-qmind-subset.ps1 -BenchmarkCase OB-005 -SelectionOutput benchmark-results/qmind-selections/qmind-selection-ob-005.json
.\benchmark-pipeline\run-qmind-subset.ps1 -BenchmarkCase OB-006 -SelectionOutput benchmark-results/qmind-selections/qmind-selection-ob-006.json
.\benchmark-pipeline\run-qmind-subset.ps1 -BenchmarkCase OB-007 -SelectionOutput benchmark-results/qmind-selections/qmind-selection-ob-007.json
```

It writes normalized canonical IDs without a UTF-8 BOM and validates them against `qmind-test-library/online-boutique-playwright-51.json` (52 tests). For OB-004 it fails if `payment-order-completion-confirms-success` is missing.

When the QMind CLI/API returns dynamic risk diagnostics, `run-qmind-subset.ps1` preserves `business_metrics.risk_coverage`, `business_metrics.top_risk_coverage`, `business_metrics.residual_risk`, and `business_metrics.risk_efficiency` in the saved selection artifact. These diagnostics are not synthesized by the benchmark pipeline; they require QMind CLI/API subset artifacts that include `business_metrics` or equivalent risk fields.

Dynamic Risk Intelligence metrics are interpreted as follows:

| Metric | Meaning |
| --- | --- |
| Observed Risk Coverage | Percentage of currently observed system risk covered by the selected tests |
| Critical Risk Captured | Percentage of the highest-priority risk band captured by the selected tests |
| Residual Risk | Observed risk left uncovered after selection |
| Risk Density | Amount of risk information captured per executed test |

Residual Risk is not random leftover risk and is not expected to be zero; it is mostly lower-priority risk intentionally left uncovered when execution cost outweighs expected value. Risk Density values above 1.0 mean the selected tests are denser in risk information than an average test set. In this benchmark, Quantik Mind executed 19.3 tests on average out of 52, reduced execution volume by 62.9%, detected 7/7 benchmark defects, and captured 72.5% average critical observed risk under the defined scenarios.

`evaluate-qmind.ps1` writes a QMind evaluation JSON. Pass `-Scenario OB-001` to evaluate one benchmark case.

Use `-DryRun` on the QMind-facing scripts to inspect the command path without contacting the API. Dry runs warn when `.env` still contains placeholders.

## Baseline validation

Baseline validation runs the full canonical 52-test Playwright suite against a clean Online Boutique deployment before defect scenarios are implemented. This verifies that the test harness and deployed application are stable before any scenario-specific failures are used as benchmark evidence.

Example:

```powershell
powershell -ExecutionPolicy Bypass -File benchmark-pipeline/run-baseline-validation.ps1 -FrontendUrl "http://34.185.198.67/" -Workers 2
```

The helper writes Playwright reports under `benchmark-runs/baseline-validation` by default. It uses 2 Playwright workers by default for Online Boutique benchmark stability, and generated outputs under `benchmark-runs/` are ignored by git.

## Scenario-aware defect recall evaluator

`evaluate-defect-recall.py` evaluates whether a selected test set detects the benchmark defect scenarios described by the defect oracle. It reports defect recall, execution reduction, and per-scenario detection details. Pass `--scenario OB-001` to score one benchmark case at a time after selection.

Example:

```powershell
python benchmark-pipeline/evaluate-defect-recall.py --oracle defect-oracle/online-boutique-defect-oracle.v2.json --selected benchmark-runs/qmind-online-boutique/selected-tests-51.json --method qmind --use-validated --library-api benchmark-runs/qmind-online-boutique/library-api-51.json
```

The selected tests input can be a JSON object with `selected_tests`, a JSON array of test IDs, or a qmind-like object containing selected test objects with identifiers such as `id`, `test_id`, `name`, or `title`. Test identifiers are normalized to canonical strings before scoring.

### Normalizing qmind subset output

`normalize-qmind-selection.py` converts raw qmind subset output into the canonical `selected_tests` JSON consumed by the benchmark comparator. If raw JSON contains QMind dynamic risk diagnostics, the normalizer carries those fields through alongside the normalized test IDs.

```powershell
python benchmark-pipeline/normalize-qmind-selection.py `
  benchmark-runs/qmind-online-boutique/qmind-subset-51-raw.txt `
  benchmark-runs/qmind-online-boutique/selected-tests-51.json `
  --library-api benchmark-runs/qmind-online-boutique/library-api-51.json
```

Until scenario validation is completed, the evaluator uses `expected_detecting_tests` from the oracle by default. Pass `--use-validated` to evaluate against `validated_detecting_tests` once those fields have been populated.

## Defect oracle sanity checker

`check-defect-oracle.py` validates that the Online Boutique defect oracle references tests from the canonical 51-test qmind library before recall numbers are published.

Example:

```powershell
python benchmark-pipeline/check-defect-oracle.py --oracle defect-oracle/online-boutique-defect-oracle.v2.json --library qmind-test-library/online-boutique-playwright-51.json
```

Missing `expected_detecting_tests` IDs are errors because defect recall depends on those exact identifiers. Unknown `expected_unaffected_tests` values are warnings by default because that field may contain broad group labels instead of concrete test IDs; pass `--strict` to make those warnings fail the check.

Run this checker before publishing benchmark results so placeholder or stale oracle entries are caught before they skew recall measurements.

## Benchmark comparison methods

Use these four method names when publishing benchmark output:

1. Traditional Approach (Full Suite)
   - Executes the full 52-test suite.
   - Performs no prioritization and uses no risk model.
   - Serves as the recall baseline with zero execution reduction.
2. Random Approach
   - Selects 26 tests, exactly 50% of the 52-test suite, with deterministic seed 42.
   - Uses no code-change, history, runtime, or risk information.
   - Serves as the fixed statistical baseline.
3. History + Code Change Approach
   - Uses historical test/failure metadata, test metadata, and changed files.
   - Estimates risk from static history and code-change signals.
   - Does not calculate dynamic runtime risk because it does not consume live observability signals.
   - Represents a strong code-change-aware baseline, not a third-party proprietary product implementation.
4. Quantik Mind
   - Uses history, code changes, test metadata, and live runtime observability.
   - Dynamically recalculates risk at selection time using signals such as latency, error rate, request rate, and service health.
   - Selects tests based on current system risk, not only static change impact.
   - Complements history/code-change-based selection by adding runtime context.

Machine-readable method slugs are `full-suite`, `random`, `history-code-change`, and `qmind`.

### Final comparison generator

`generate-final-comparison.ps1` regenerates the published final comparison artifacts from committed inputs:

```powershell
.\benchmark-pipeline\generate-final-comparison.ps1
```

It writes `benchmark-results/final-comparison/final-comparison.json`, `docs/final-benchmark-comparison.md`, aggregate method evaluations, and per-case Full Suite, Random, History + Code Change, and QMind scoring artifacts for OB-001 through OB-007.

The generator treats OB-001 through OB-007 as benchmark cases. OB-001 through OB-004 are code-change controls, OB-005 and OB-007 are runtime-aware, and OB-006 is combined-signal. Random uses 26 tests with seed 42 and writes a per-case selection artifact. History + Code Change uses 15 tests per case and reads only the canonical library, history-style metadata, and changed files from `benchmark-pipeline/scenarios.json`; oracle detecting tests are used only by `evaluate-defect-recall.py`.

Interpret final comparison output as recall first, execution reduction second, with category breakdowns always shown. It is not a "lowest test count wins" report and not a vendor head-to-head: History + Code Change reaches 5/7 recall with 15 average tests and 71.2% execution reduction, while Quantik Mind reaches 7/7 recall with 19.3 average tests and 62.9% execution reduction. Quantik Mind detects the two runtime-aware cases (OB-005 and OB-007) that History + Code Change misses, at the cost of 4.3 more tests on average.

The committed OB-005, OB-006, and OB-007 QMind artifacts are distinct: OB-005 selects 21 tests, OB-006 selects 22 tests, OB-007 selects 22 tests, and each reports different risk metrics. OB-006 should be interpreted as the productcatalogservice ListProducts combined-signal case. OB-007 should be interpreted as the recommendationservice runtime behavioral degradation case.

### Scenario quick reference

| Scenario | Category | Changed area | Injected defect | Expected detecting area |
| --- | --- | --- | --- | --- |
| OB-001 Checkout Regression | Code Change | `src/frontend/templates/cart.html`, `src/frontend/handlers.go` | Checkout fields/actions stop rendering after cart add | Checkout page and checkout form tests |
| OB-002 Cart Regression | Code Change | `src/cartservice/src/services/CartService.cs`, `src/cartservice/src/cartstore/RedisCartStore.cs`, `src/frontend/handlers.go` | Add-to-cart fails deterministically | Cart add/view behavior from product detail |
| OB-003 Product Detail Regression | Code Change | `src/productcatalogservice/product_catalog.go`, `src/productcatalogservice/products.json`, `src/frontend/templates/product.html` | Product detail lookup fails or returns unusable data | Product detail page tests |
| OB-004 Payment Regression | Code Change | `src/paymentservice/charge.js` | Valid card payments are rejected | Payment-aware successful order completion |
| OB-005 Currency Data Corruption | Runtime Aware | `src/currencyservice/data/currency_conversion.json` | Corrupted USD conversion data causes currencyservice/frontend homepage failures under standard traffic | Homepage rendering tests selected from runtime observability signals |
| OB-006 Product Catalog ListProducts Cascade | Combined Signal | `src/productcatalogservice/product_catalog.go` | Product catalog ListProducts latency or errors cascade into frontend homepage/product-grid rendering failure | Product catalog, product-detail, homepage, and product-grid tests selected from combined productcatalogservice code-change and frontend runtime impact |
| OB-007 Runtime Observability Gap | Runtime Aware | `src/adservice/src/main/java/hipstershop/AdService.java` | Harmless adservice commit coincides with independently injected recommendationservice runtime pressure; no adservice tests exist in the library so the guardrail has no effect | Recommendation-section test selected from Prometheus-visible recommendationservice latency evidence; History + Code Change follows the adservice commit and misses the recommendation oracle |

For OB-005, History + Code Change receives only currency data changed-file context; it does not receive runtime metrics or oracle detecting tests. QMind detection must come from runtime observability showing elevated currencyservice and frontend error rates. For OB-006, the changed file points to productcatalogservice and QMind detection must come from combined productcatalogservice degradation and frontend homepage/product-grid impact. For OB-007, the declared changed file is a harmless adservice source file (`src/adservice/src/main/java/hipstershop/AdService.java`); runtime pressure is injected independently on recommendationservice, and QMind detection must come from Prometheus-visible recommendationservice latency evidence rather than any commit or guardrail signal.

QMind is also evaluated per benchmark case. Normal mode calls the live QMind subset path and creates canonical artifacts at:

- `benchmark-results/qmind-selections/qmind-selection-ob-001.json`
- `benchmark-results/qmind-selections/qmind-selection-ob-002.json`
- `benchmark-results/qmind-selections/qmind-selection-ob-003.json`
- `benchmark-results/qmind-selections/qmind-selection-ob-004.json`
- `benchmark-results/qmind-selections/qmind-selection-ob-005.json`
- `benchmark-results/qmind-selections/qmind-selection-ob-006.json`
- `benchmark-results/qmind-selections/qmind-selection-ob-007.json`

It fails clearly if QMind configuration is missing, the CLI is unavailable, the API is unreachable, observability is not configured, or the library/project state is not synced. It also fails if a QMind selection contains non-canonical test IDs, or if the OB-004 QMind selection does not include `payment-order-completion-confirms-success`.

To reuse committed per-case QMind selections instead of calling live QMind:

```powershell
.\benchmark-pipeline\generate-final-comparison.ps1 -UseExistingQMindSelections
```

That mode requires all seven committed per-case QMind artifacts to exist and validate.

### Random Approach selector

`select-random-approach.py` selects a deterministic random subset from the canonical 51-test library. Pass `--size` directly, or use `--same-size-as` to match an existing selected-test JSON such as a Quantik Mind selection.

```powershell
python benchmark-pipeline/select-random-approach.py --library qmind-test-library/online-boutique-playwright-51.json --size 11 --seed 42
```

### History + Code Change Approach selector

`select-history-code-change-approach.py` scores tests using transparent deterministic rules: high-risk ID keywords, historical criticality metadata, changed-file tokens, and code-mapping overlap. It does not read the defect oracle; the `--oracle` option is retained only as deprecated compatibility input and is ignored.

```powershell
python benchmark-pipeline/select-history-code-change-approach.py --library qmind-test-library/online-boutique-playwright-51.json --scenarios benchmark-pipeline/scenarios.json --size 15 --scenario OB-001
```

### Evaluating selector output

Write selector output to a file with `--output`, then pass that file to `evaluate-defect-recall.py`.

```powershell
python benchmark-pipeline/select-random-approach.py --size 26 --seed 42 --benchmark-case OB-001 --output benchmark-runs/random-ob-001-selection.json
python benchmark-pipeline/evaluate-defect-recall.py --oracle defect-oracle/online-boutique-defect-oracle.v2.json --selected benchmark-runs/random-ob-001-selection.json --method random --scenario OB-001 --use-validated

python benchmark-pipeline/select-history-code-change-approach.py --size 11 --scenario OB-001 --output benchmark-runs/history-code-change-ob-001-selection.json
python benchmark-pipeline/evaluate-defect-recall.py --oracle defect-oracle/online-boutique-defect-oracle.v2.json --selected benchmark-runs/history-code-change-ob-001-selection.json --method history-code-change --scenario OB-001 --use-validated
```

## Expected recall matrix runner

`run-expected-recall-matrix.py` runs a single expected-oracle comparison matrix across the four benchmark methods: Traditional Approach (Full Suite), Random Approach, History + Code Change Approach, and Quantik Mind. It loads the canonical 52-test library, infers the Quantik Mind selection size from the selected-test file, builds deterministic baseline selections, and reports expected defect recall and execution reduction.

This runner uses `expected_detecting_tests` from the oracle. The final comparison path uses per-case validated oracle entries for OB-001 through OB-007; the expected runner is retained for pipeline validation only and must not be presented as the final benchmark result.

Example:

```powershell
python benchmark-pipeline/run-expected-recall-matrix.py `
  --oracle defect-oracle/online-boutique-defect-oracle.v2.json `
  --library qmind-test-library/online-boutique-playwright-51.json `
  --qmind-selected benchmark-runs/qmind-online-boutique/selected-tests-51.json `
  --scenarios benchmark-pipeline/scenarios.json
```

The script always prints the JSON summary to stdout. Use `--output-json` and `--output-md` to write JSON and Markdown summaries:

```powershell
python benchmark-pipeline/run-expected-recall-matrix.py --output-json benchmark-runs/expected-recall-matrix.json --output-md benchmark-runs/expected-recall-matrix.md
```

Validated benchmark results require real scenario branches, observed full-suite failures, and final oracle updates based on that failure validation.

### Validation

```powershell
python -m py_compile benchmark-pipeline/select-random-approach.py
python -m py_compile benchmark-pipeline/select-history-code-change-approach.py
python -m py_compile benchmark-pipeline/run-expected-recall-matrix.py
python -m py_compile benchmark-pipeline/normalize-qmind-selection.py benchmark-pipeline/evaluate-defect-recall.py
foreach ($file in Get-ChildItem benchmark-pipeline -Filter *.ps1) {
  $tokens = $null
  $errors = $null
  [System.Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$tokens, [ref]$errors) | Out-Null
  if ($errors.Count -gt 0) { throw "$($file.Name) has parser errors" }
}
python -m json.tool benchmark-results/final-comparison/final-comparison.json
```
