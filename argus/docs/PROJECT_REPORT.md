# ARGUS technical report and interview preparation

Prepared across 2026-10-13?14 (local time); runtime checks began on October 13. Paths below are relative to the nested `argus/` project unless explicitly prefixed with `../`. This is documentation, not a new model measurement.

Evidence convention: **[VERIFIED]** means inspected, recomputed or executed during this task; command IDs refer to the Appendix. **[RECORDED]** means historical evidence in the named file. **[CLAIMED]** means a statement in documentation without independent confirmation. **[UNVERIFIED]** means unavailable or not rerun. A label introducing a table applies to every cell in that table. Reading a historical report verifies its contents, not the historical experiment itself.

## 1. One-page summary

[VERIFIED: C01–C03] ARGUS is a prototype AI governance application: it registers AI systems, records regulatory classifications, evaluates supplied prediction batches for fairness and distribution drift, creates alerts, and generates audit PDFs. The backend is FastAPI; the dashboard is React; the database is Postgres with pgvector. The relevant implementations are `argus/api/routers/`, `argus/core/agents/`, `argus/core/registry/`, and `dashboard/src/`.

[CLAIMED: ../README.md] Its intended users are banks and other teams deploying AI in regulated settings. The README explicitly presents it as a portfolio project rather than a compliance authority. [VERIFIED: C01] The code supports that distinction: classifications are advisory, authentication accepts anonymous administrators, and several governance conclusions depend on generated text rather than validated controls.

[VERIFIED: C06–C08] The existing Docker stack was running; it was neither started nor rebuilt for this report. Its database is PostgreSQL 16.15. The EU AI Act collection contains 574 chunks, all with 384-dimensional embeddings. Three active systems exist: credit scoring, fraud detection and email spam filtering. Plain container pytest passed **118 tests**, with four warnings, in 15.29 seconds. The suite blocks real HTTP provider transport and mocks generation.

[VERIFIED: C04, frozen `tests/fixtures/*_results.json`] Tier agreement with the owner's labels is 15/15 labelled cases, 9/10 held-out cases, and 6/7 fresh cases. These are small, manually described sets measured at different code versions. Two serious false negatives remain in the historical evidence: an elderly vulnerability exploitation system was called MINIMAL_RISK, and a future-crime profiler was called HIGH_RISK rather than PROHIBITED. Neither a high confidence number nor a grounded citation guarantees a correct classification.

[VERIFIED: C04/C12] Citation scores depend on the rule. Exact raw-string matches are 2/15 labelled, 2/10 held-out and 1/7 fresh. The labelled post-run normalization gives 11/15; later canonical matching gives 6/10 held-out and 7/7 fresh **when supporting citations and checked exclusions both count**. Supporting-only canonical matching for fresh is 6/7. The README reports fresh 6/7 and calls labelled 11/15 supporting-citation matches; those descriptions do not match the saved runner's all-role definition.

[RECORDED: docs/qa_propagation_eval.md] The revised Q&A run graded eight of ten answers correct and two partly correct. Factual registry paths used no LLM; explanations and regulation summaries used one call. A single synthetic propagation update selected credit only and stored three tasks, including one additional model-generated action. This is not validation on real regulatory updates.

[VERIFIED: C09] The saved real-WeasyPrint PDF has ten pages, 29,381 bytes, and a SHA-256 matching its saved HTTP record. [CLAIMED: ../README.md] The later credit layout is five pages. [UNVERIFIED] No later five-page PDF was saved here to recheck, and no current PDF generation or browser interaction was performed in this documentation task.

[VERIFIED: C01–C03/C08] RBI has no indexed collection. It is explicitly not assessed rather than classified from memory. There is no production authentication/RBAC enforcement, no browser-tested production deployment, no large independent legal benchmark, and no working automatic update watcher wired into startup. No live LLM call was made for this report; no existing source, labels or recorded results were edited.

## 2. The problem and the design

[CLAIMED: ../README.md] The problem is that model registration, regulatory interpretation, monitoring and audit evidence are often disconnected. ARGUS attempts to put these workflows in one application. [VERIFIED: C01] The service/ORM layer links systems to monitoring snapshots, alerts, remediation tasks and audit records; this is the concrete integration implemented, rather than an automated proof of compliance.

| Decision | Evidence-based reason and implementation |
|---|---|
| Retrieval rather than fine-tuning | [VERIFIED: C01] `rag/ingestion.py` and `rag/retriever.py` supply indexed passages to generation; there is no regulatory fine-tuning pipeline. [RECORDED: docs/rag_retrieval_report.md] Retrieval diagnosis focused on exposing the actual relevant provision within the embedding window. [UNVERIFIED] No explicit experiment or commit establishes that RAG beats fine-tuning, or quantifies a training-cost advantage. |
| Provision-aware, token-bounded chunks | [RECORDED: docs/rag_retrieval_report.md; commit 1578f92] Large page chunks silently truncated before credit-scoring text. Exact headings, heading prefixes, page provenance and token budgets address that measured failure. |
| Pin the prohibition screen and classification anchors | [RECORDED: docs/prohibition_screen_report.md; commits 1d1856a, d1c483e] One Article 5 chunk could miss point 1(b). All five paragraph-1 chunks are now selected, plus Article 6, Article 50 and the nearest Annex III sub-chunk. Recitals do not consume classification slots. |
| Description-only retrieval | [VERIFIED: C01] `_classify_single` assigns `query = system_purpose`. [RECORDED: docs/prohibition_screen_report.md] Registrar-inferred fields previously changed the pinned chunk. The regression test fixes that source of variation, without promising stability after corpus/model changes. |
| Citation identity grounding | [VERIFIED: C01] `llm.py:ground_citations` checks article/annex identity against metadata and drops unsupported entries. [RECORDED: commit a44a9b5; v2 fixtures] Annex titles mentioning Article 6 previously caused spurious grounding failures. Titles and excerpts are no longer treated as the citation's own identity. |
| Deterministic SQL-backed Q&A facts | [RECORDED: docs/qa_propagation_eval.md; commit 7bdd33c] Missing system names and stored reasoning made earlier answers partial; a separate LLM router also doubled calls. Current factual answers use selected rows, with row sources, rather than generated counts. |
| Provider interface and bounded fallback | [VERIFIED: C01] `core/llm.py` contains `LLMProvider`, `AnthropicProvider`, `GeminiProvider`, `LLMService` and process-wide budgeting. [RECORDED: commit 5376b7d] The explicit provider-switch change includes caching, caps and grounding. No-provider/error paths return rule-based results with review flags. |
| No unsupported framework assessment | [VERIFIED: C01] `_classify_single` checks `has_corpus` before generation and returns `not_assessed_no_corpus` with no tier/citations/obligations. The aggregate tier considers assessed frameworks only. |
| Reproducible synthetic demonstrations | [VERIFIED: C01/C02] Demo trainers use fixed random seeds and opt-in bias/drift injection. [RECORDED: commits 70f15fa, 0e9432e] Earlier demonstrations did not reliably reach the advertised alert conditions. Injection is disclosed; it is not evidence of real-world discrimination or drift prevalence. |

[VERIFIED: C01] These are Python classes and service calls, not a LangGraph orchestration graph. Some class docstrings still say “Claude” despite provider selection, and dormant RBI prompts remain despite the no-corpus gate. Implementation and active control flow take precedence over those stale descriptions.

## 3. How it works end to end

### Registration and classification

[VERIFIED: C01/C03] `api/routers/registry.py:register_system` accepts `AISystemCreate`. Before any generation, `RegistryService.ensure_registration_available` rejects an active exact name/version duplicate with HTTP 409. For Postgres it takes a transaction-scoped advisory lock using the name/version identity; explicit new versions are allowed. This is not a database unique constraint on the tuple, so direct database writes bypass the service policy.

[VERIFIED: C01] `RegistrarAgent.process` in `core/agents/registrar.py` infers metadata and generates a model card through shared `generate_json(RegistrationOutput, ...)`. User-supplied fields remain preferred. A model card with generic placeholders is possible; generation is not model validation. With EU alone, a normal uncached registration needs one Registrar generation and one classification generation, before bounded retries.

[VERIFIED: C01] `RiskClassifierAgent.classify` maps jurisdictions to framework handlers, calls `_classify_single`, and collects per-framework status, tier, confidence, reasoning, supporting citations, exclusions, obligations, provenance and review reasons. `_classify_single` checks corpus existence, retrieves using the submitted purpose only, and checks the Article 5 screen before calling `ClassificationOutput` generation. The supplied prompt also contains name, types, data-source and demographic fields, but those do not select the retrieval context.

[VERIFIED: C01] `RegulatoryRetriever.retrieve_for_classification_with_score` uses the same PGVector distance strategy as ordinary search. It retrieves all Article 5 chunks and `article_five_screen` selects the paragraph-1 interval, including the point-(h) continuation and paragraph-2 boundary. It selects the nearest Article 6 chunk, nearest Article 50 chunk and nearest Annex III chunk, then fills a unique non-recital slot. It sorts the selected set by distance. The effective target is `max(k, screen_chunk_count + 4)`, so the current screen produces nine chunks even when the caller passes `k=5`.

[VERIFIED: C01] `prohibited_screen_complete` checks start/end regexes, contiguous chunk indices and all clause markers (a)–(h). Missing coverage withholds the tier and returns `context_incomplete`, null confidence and `prohibited_screen_incomplete`, without classification generation. The ORM still stores UNCLASSIFIED when no tier exists; `AISystemResponse.classification_provenance` exposes the incomplete/null state. This is a text-structure guard, not a semantic proof that every exception is understood.

[VERIFIED: C01] `LLMService.generate_json` runs synchronous generation in a worker thread. The effective prompt includes the schema plus chunk text/metadata; the classifier already includes formatted passages, so those passages are duplicated in the transmitted input. Cache identity hashes provider, model, effective prompt and a citation-identity version marker. A shared lock serializes generation and applies a per-process call cap and spacing. Invalid JSON/schema output gets one repair retry; quota/rate failures get at most two backoff retries, within a maximum four-attempt loop. Q&A explicitly limits this to one attempt. SDK retry configuration also limits hidden retries.

[VERIFIED: C01] Valid JSON is grounded against supplied chunks; unsupported citations are dropped and preserved in `dropped_citations` where available. `split_citation_roles` separates checked exclusions, automatically moving Article 5 away from support for minimal/limited tiers and Article 6 away from support for minimal tiers. `canonicalize_citation` retains raw fields and builds display strings. Supporting completeness and deterministic tier/citation consistency add review reasons. The highest assessed framework tier becomes the overall tier. These checks do not establish that a cited paragraph applies to the described system.

[VERIFIED: C01] `RegistryService.register_system` assigns a public slug plus a short UUID suffix and stores the enriched fields, summary, per-framework JSON and card. It commits before returning. A broad persistence-error handler returns an in-memory `SimpleNamespace`; this can make a response look successful without durable registration. It is a development fallback, not an alternative reliable storage system.

### Fairness, drift and alerts

[VERIFIED: C01] `monitoring.py:evaluate_system` resolves the system UUID, converts supplied arrays and calls `DriftFairnessMonitor.evaluate`. It accepts `sensitive_feature_name` and `sensitive_feature_values`, optional reference/current feature data, labels, predictions and probabilities. This evaluates a submitted batch; it does not automatically poll prediction endpoints.

[VERIFIED: C01] `_demographic_parity` uses Fairlearn's demographic parity difference; `_equalized_odds` uses Fairlearn's equalized odds difference. `_calibration_diff` reports the maximum, across groups, absolute difference between mean probability and observed positive rate. It is not a full calibration curve or a between-group calibration-gap statistic. Failures in these helpers are caught and can return zero, so a zero is not always proof of fairness.

[VERIFIED: C01] `_compute_psi` takes numeric columns present in both batches, makes up to ten quantile bins from reference data, makes edge buckets infinite, drops missing values, smooths proportions with a floor of 0.0001 and renormalizes. It sums `(current_fraction - reference_fraction) * log(current_fraction / reference_fraction)` per feature. Constant/empty columns can be skipped; categorical drift is not evaluated. `_check_threshold` raises WARNING or CRITICAL per feature; `psi_overall` is the arithmetic mean of available feature values.

[VERIFIED: C01] The route saves a `FairnessSnapshot` through `save_fairness_snapshot` and creates `GovernanceAlert` rows for violations. Payloads contain metric, value, threshold and affected feature; fairness payloads additionally contain protected attribute and all compared groups. “Compared groups” does not identify only the extreme pair when more than two groups exist. `run_bias_demo.py` passes the attribute name. Calibration is saved but does not trigger its own alert.

[VERIFIED: C01] `core/regulatory_references.py:alert_reference_text` standardizes marked unverified RBI references to `RBI: not assessed (no corpus indexed)` at display boundaries. New demographic-parity/drift references use the constant rather than invented RBI section strings. This does not rewrite old alert rows. EU Article 10(2) is a relevance mapping; it is not a legal finding from a numeric gap.

### Audit dossier

[VERIFIED: C01] `audit.py:generate_dossier` calls `AuditGeneratorAgent.generate`. `RegistryService.get_system_for_audit` gathers the system, recent snapshots, unresolved alerts and open/in-progress tasks. `AUDIT_TEMPLATE` is an inline Jinja template in `core/agents/audit_generator.py`; no LLM is called. The template shows overview, classification/provenance/reasoning and advisory notice, citations/obligations, monitoring history, alerts, remediation and audit metadata. Citation excerpts are cut at a word boundary.

[VERIFIED: C01] The generator renders HTML with a placeholder, hashes that pre-insertion HTML, then inserts that hash and renders again. Real WeasyPrint writes PDF bytes. It hashes the PDF bytes separately, writes a timestamped file and stores that PDF SHA-256 in `AuditRecord.content_hash`. The HTML hash is neither the PDF hash nor a hash of the final HTML after insertion. The download endpoint returns the stored file as PDF.

[VERIFIED: C01] The PDF lists expected obligations rather than verified control completion. Snapshot rows and summary text still use hardcoded thresholds; the displayed status cell only checks demographic parity even if equalized odds or PSI determines row coloring. The generic HIGH_RISK plain-language explanation refers specifically to credit access. Thus the template is not yet reliable for every high-risk domain.

### Regulatory propagation

[VERIFIED: C01] `RegPropagationAgent.process_file` reads a text update, calls `_extract_update` with `UpdateOutput`, stores `RegulatoryUpdate`, then `_find_affected_systems` reads active systems and asks for `AffectedSystemsOutput.system_ids`. The impact prompt includes public IDs, names and the first 100 purpose characters. `_create_tasks` creates a remediation task and alert for each action/system, using valid ORM UUIDs, then the file is renamed `.processed`.

[VERIFIED: C01] Unknown generated IDs are silently filtered during row selection. The no-provider impact fallback selects all supplied systems. Due-date choices of 30/90/180 days are application urgency policy, not deadlines verified against law. Writes occur through service commits rather than one atomic entire-update transaction. `watch` and `_scan_and_process` exist, but no startup watcher or Settings `update_dir` field wires them into the running API.

### Governance Q&A

[VERIFIED: C01] `qa.py:answer_question` checks regulation patterns, then supported registry vocabulary and question patterns. Out-of-scope questions return fixed `DECLINE` before provider lookup. Supported facts load active system rows, match names/IDs, filter requested tiers/jurisdictions or unresolved alerts, and construct deterministic text with `row_sources`. Counts are computed from selected rows in Python rather than SQL COUNT queries; “SQL-backed” is more precise than “all computation occurs in SQL.”

[VERIFIED: C01] “Why” selects one system and calls `explain_system`, which supplies stored per-framework reasoning, citations, provenance and flags, never reclassifies it. The response deterministically states the original tier producer; separate `llm_provider`/`llm_model` fields describe the answer producer. `regulation_answer` filters the vector search by explicit article number before selecting results; empty retrieval returns `not found in the indexed text` without generation. Nonempty retrieval uses `AnswerOutput`, supplied chunks and one attempt. Q&A does not mutate governance tables but may write shared cache/usage files.

[VERIFIED: C01] `QAResponse` exposes answer, sources, citations, query_type, provider/model, needs_review/reasons, row_sources, stored_classification and status. Keyword routing supports common questions, not arbitrary natural-language SQL. If no entity matches, several factual paths default to all systems; an unrecognized system name can therefore yield a misleading global answer.

### RAG ingestion

[VERIFIED: C01] `rag/ingestion.py:load_pdf_documents` uses PyMuPDF and returns text with page/font/layout hints. `RegulatoryTextSplitter.split` recognizes standalone Article/ANNEX headings, retains cross-page section state, and tags pre-Chapter-I text as recitals. Annex III is separated by numbered area and lettered subpoint. `_subsplit` prefixes the heading, budgets all-MiniLM tokens including special tokens and uses a small word-aligned overlap.

[VERIFIED: C01] `RegulatoryIngester.ingest` uses `HuggingFaceEmbeddings`, `langchain_postgres.PGVector(connection=..., embeddings=..., pre_delete_collection=True)` and `add_documents`. Retriever construction also uses `connection=`/`embeddings=`. The active path does not call `from_documents`; its historical factory signature used singular `embedding`. URLs are converted with SQLAlchemy to `postgresql+psycopg`. `pre_delete_collection=True` replaces the chosen framework collection before writing. `reset_collection` only removes a cached store; it does not itself delete rows. This prevents duplicate append ingestion, but is replacement rather than an incremental, transactional update; interruption can leave missing/partial data.

[RECORDED: docs/rag_retrieval_report.md] The current corpus was extracted from a 144-page EU AI Act PDF. Heading/section/source metadata includes both zero-based page indices and one-based PDF page numbers. These are PDF positions, not necessarily the law's printed pagination. Index provenance does not verify later amendments or legal applicability dates.

### Database tables and stored fields

[VERIFIED: C03/C08] The following are actual ORM columns, excluding relationship attributes. The current database contains these six application tables and two PGVector tables. Public `system_id` is a readable unique identifier; alert/snapshot/task/audit foreign keys refer to the system's UUID `id`, not the public slug.

| Table | Actual stored columns |
| --- | --- |
| ai_systems | `id`, `system_id`, `name`, `version`, `purpose`, `model_type`, `output_type`, `owner_team`, `owner_email`, `data_sources`, `affected_demographics`, `jurisdictions`, `risk_tier`, `risk_classification_reasoning`, `regulatory_citations`, `model_card`, `last_classified_at`, `monitoring_enabled`, `prediction_endpoint`, `is_active`, `registered_at`, `updated_at` |
| governance_alerts | `id`, `system_id`, `alert_type`, `severity`, `title`, `description`, `payload`, `regulatory_references`, `resolved`, `resolved_at`, `created_at` |
| fairness_snapshots | `id`, `system_id`, `demographic_parity_diff`, `equalized_odds_diff`, `calibration_diff`, `psi_score`, `drifted_features`, `metrics_detail`, `sample_size`, `evaluated_at` |
| regulatory_updates | `id`, `framework`, `source_url`, `title`, `summary`, `affected_articles`, `raw_text`, `published_at`, `ingested_at` |
| remediation_tasks | `id`, `system_id`, `regulatory_update_id`, `title`, `description`, `status`, `assigned_to`, `due_date`, `resolved_at`, `created_at` |
| audit_records | `id`, `system_id`, `generated_by`, `pdf_path`, `content_hash`, `compliance_summary`, `generated_at` |

[VERIFIED: C01/C08] Read-only information_schema queries confirmed exact PGVector columns: `langchain_pg_collection` has `uuid`, `name`, `cmetadata`; `langchain_pg_embedding` has `id`, `collection_id`, `embedding`, `document`, `cmetadata`. The six ORM table column lists above also match the current database schema. Framework collections are named `regulations_<framework>`. Today the only nonempty collection is `regulations_eu_ai_act`. [UNVERIFIED] Production migrations, backup/restore and failover have not been exercised in this task; Alembic is listed but current initialization uses `Base.metadata.create_all`.

## 4. Tech stack: what each piece is for

[VERIFIED: C01–C03] Versions below are dependency declarations, not a claim that the running image or every transitive package exactly matches them. “Direct” means an import plus an active code path, “indirect” means framework/driver/tool use without a project import, and “listed; no direct project use found” is the result of the source/import search. It does not prove a package is unused inside other dependencies. Test-only usage is separated from production usage.

| Python declaration | Version | Project purpose | Use evidence |
| --- | --- | --- | --- |
| fastapi | 0.110.0 | HTTP API routes, dependencies and OpenAPI | [VERIFIED: C01?C03] Direct: `argus/api/deps.py`, `argus/api/main.py`, `argus/api/routers/audit.py` |
| uvicorn[standard] | 0.29.0 | ASGI server, Docker command and local main | [VERIFIED: C01?C03] Direct: `argus/api/main.py` |
| pydantic | 2.12.5 | API and generation validation schemas | [VERIFIED: C01?C03] Direct: `argus/config.py`, `argus/core/llm.py`, `argus/core/llm_schemas.py` |
| pydantic-settings | 2.2.1 | Environment Settings model | [VERIFIED: C01?C03] Direct: `argus/config.py` |
| python-multipart | 0.0.9 | Declared forms/uploads; no multipart route found | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| python-jose[cryptography] | 3.3.0 | JWT validation when credentials supplied | [VERIFIED: C01?C03] Direct: `argus/api/deps.py` |
| passlib[bcrypt] | 1.7.4 | Declared password hashing; no password flow found | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| sqlalchemy[asyncio] | 2.0.29 | Async registry ORM, sync vector metadata/driver URLs | [VERIFIED: C01?C03] Direct: `argus/api/routers/audit.py`, `argus/api/routers/monitoring.py`, `argus/api/routers/qa.py` |
| asyncpg | 0.29.0 | Async Postgres driver selected by Compose DATABASE_URL | [VERIFIED: C01?C03] Indirect/tool: driver URL in Compose/database.py |
| alembic | 1.13.1 | Declared migrations; active initialization uses create_all | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| psycopg2-binary | 2.9.9 | Alternative driver; active RAG selects psycopg 3 | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| psycopg[binary] | 3.2.1 | Binary psycopg 3 synchronous driver selected by RAG URLs | [VERIFIED: C01?C03] Indirect/tool: RAG driver URL |
| pgvector | 0.2.5 | Vector type/store integration via langchain_postgres and DB extension | [VERIFIED: C01?C03] Indirect/tool: langchain_postgres/database extension |
| anthropic | 0.28.0 | Direct Anthropic provider SDK; live operation not verified | [VERIFIED: C01?C03] Direct: `argus/core/llm.py`, `tests/test_llm.py` |
| google-genai | 2.28.0 | Official Gemini provider SDK | [VERIFIED: C01?C03] Direct: `argus/core/llm.py`, `tests/test_llm.py` |
| tenacity | 8.5.0 | Declared retry utility; active service retry loop handwritten | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| langgraph | 0.2.0 | Declared orchestration library; no graph import/construction found | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| langchain | 0.2.0 | Document container in RAG, grounding and Q&A | [VERIFIED: C01?C03] Direct: `argus/api/routers/qa.py`, `argus/rag/ingestion.py`, `argus/rag/retriever.py` |
| langchain-anthropic | 0.1.15 | Declared wrapper; active provider uses direct SDK | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| langchain-community | 0.2.0 | Declared integrations; no project import found | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| langchain-postgres | 0.0.6 | PGVector ingestion/filter/similarity store | [VERIFIED: C01?C03] Direct: `argus/rag/ingestion.py`, `argus/rag/retriever.py` |
| langchain-text-splitters | 0.2.0 | Declared splitter; active splitting is custom | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| langchain-huggingface | 0.0.3 | HuggingFaceEmbeddings model/tokenizer wrapper | [VERIFIED: C01?C03] Direct: `argus/rag/ingestion.py`, `argus/rag/retriever.py` |
| sentence-transformers | 3.0.1 | all-MiniLM model/tokenizer through embedding wrapper client | [VERIFIED: C01?C03] Indirect/tool: HuggingFaceEmbeddings client |
| pypdf | 4.2.0 | Test PDF page/text extraction; no longer ingestion extractor | [VERIFIED: C01?C03] Direct (test-only): `tests/test_audit_generator.py` |
| pymupdf | 1.28.2 | Ingestion PDF text/layout extraction | [VERIFIED: C01?C03] Direct: `argus/rag/ingestion.py` |
| tiktoken | 0.7.0 | Declared tokenizer; current chunking uses model WordPiece | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| scikit-learn | 1.4.2 | Demo model training, features, metrics and splitting | [VERIFIED: C01?C03] Direct: `demo_models/credit_scoring/train.py`, `demo_models/doc_classifier/train.py`, `demo_models/fraud_detection/train.py` |
| xgboost | 2.0.3 | Credit scoring demo trainer | [VERIFIED: C01?C03] Direct: `demo_models/credit_scoring/train.py` |
| fairlearn | 0.10.0 | Demographic parity/equalized odds metrics | [VERIFIED: C01?C03] Direct: `argus/core/agents/drift_monitor.py` |
| scipy | 1.13.0 | Declared numeric stack; no direct import; sklearn/fairlearn dependency | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| numpy | 1.26.4 | Batch arrays, histogram/PSI and demo training | [VERIFIED: C01?C03] Direct: `argus/api/routers/monitoring.py`, `argus/core/agents/drift_monitor.py`, `demo_models/credit_scoring/train.py` |
| pandas | 2.2.2 | Frames, group metrics and artifact loading | [VERIFIED: C01?C03] Direct: `argus/core/agents/drift_monitor.py`, `demo_models/credit_scoring/train.py`, `demo_models/doc_classifier/train.py` |
| imbalanced-learn | 0.12.3 | Declared resampling; no active import found | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| weasyprint | 62.3 | Real HTML-to-PDF renderer, lazy audit import | [VERIFIED: C01?C03] Direct: `argus/core/agents/audit_generator.py`, `tests/test_audit_generator.py` |
| pydyf | 0.10.0 | Pinned WeasyPrint PDF backend compatibility | [VERIFIED: C01?C03] Indirect/tool: WeasyPrint backend; docs/real_weasyprint_report.md |
| jinja2 | 3.1.4 | Inline audit HTML rendering | [VERIFIED: C01?C03] Direct: `argus/core/agents/audit_generator.py` |
| prometheus-fastapi-instrumentator | 7.0.0 | Automatic FastAPI instrumentation and /metrics | [VERIFIED: C01?C03] Direct: `argus/api/main.py` |
| structlog | 24.2.0 | API structured logging configuration | [VERIFIED: C01?C03] Direct: `argus/api/main.py` |
| python-dotenv | 1.0.1 | Indirect dotenv parsing through pydantic-settings | [VERIFIED: C01?C03] Indirect/tool: Settings.Config.env_file |
| httpx | 0.28.1 | SDK client compatibility, demo requests and mocked tests | [VERIFIED: C01?C03] Direct: `argus/core/llm.py`, `scripts/run_bias_demo.py`, `scripts/run_demo_data.py` |
| feedparser | 6.0.11 | Declared feeds; no automatic feed ingestion found | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| aiofiles | 23.2.1 | Declared async files; no import found | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| aiohttp | 3.9.5 | Declared HTTP client; active calls use SDK/httpx | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| pyyaml | 6.0.1 | Declared YAML parser; default_policy is not loaded | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| markdown | 3.6 | Declared Markdown rendering; no import found | [VERIFIED: C01?C03] Listed; no direct project import/use found |
| pytest | 8.2.0 | Unit/local/regression tests | [VERIFIED: C01?C03] Direct (test-only): `tests/conftest.py`, `tests/test_audit_generator.py`, `tests/test_canonical_citations.py` |
| pytest-asyncio | 0.23.6 | Async pytest plugin/markers and event_loop fixture | [VERIFIED: C01?C03] Indirect/tool: async markers/conftest loop fixture |
| pytest-cov | 5.0.0 | Declared coverage plugin; no coverage run | [VERIFIED: C01?C03] Indirect/tool: declared plugin only; coverage not exercised |
| ruff | 0.4.4 | Declared linter; no lint run | [VERIFIED: C01?C03] Listed; no direct project import/use found |

[VERIFIED: C01/C02] `torch` is intentionally installed in `Dockerfile.backend` from the CPU wheel index before requirements. It is not pinned in `requirements.txt`. [RECORDED: docs/rag_retrieval_report.md] One rebuilt image was inspected with torch 2.14.1+cpu and no CUDA/NVIDIA distributions. [UNVERIFIED] Today's installed torch version and future resolver behavior were not inspected. The SQLite fallback requests `aiosqlite`, which is absent from the declared requirements; its availability cannot be assumed in a clean environment.

| Node declaration | Version range | Group | Purpose | Use evidence |
| --- | --- | --- | --- | --- |
| axios | ^1.7.4 | dependencies | API HTTP client | [VERIFIED: C01?C03] Direct: dashboard/src/api/argusApi.ts |
| react | ^18.3.1 | dependencies | Page hooks/state/JSX | [VERIFIED: C01?C03] Direct: dashboard/src/main.tsx, dashboard/src/pages/Audit.tsx, dashboard/src/pages/Dashboard.tsx |
| react-dom | ^18.3.1 | dependencies | createRoot browser rendering | [VERIFIED: C01?C03] Indirect compile/tool use in scripts/TypeScript config |
| react-router-dom | ^6.16.0 | dependencies | Routes/links/parameters | [VERIFIED: C01?C03] Direct: dashboard/src/App.tsx, dashboard/src/main.tsx, dashboard/src/pages/Registry.tsx |
| recharts | ^2.9.1 | dependencies | Declared charts; no import found | [VERIFIED: C01?C03] Listed; no import/use found |
| @types/react | ^18.3.3 | devDependencies | Compile-time React types | [VERIFIED: C01?C03] Indirect compile/tool use in scripts/TypeScript config |
| @types/react-dom | ^18.3.0 | devDependencies | Compile-time DOM rendering types | [VERIFIED: C01?C03] Indirect compile/tool use in scripts/TypeScript config |
| @vitejs/plugin-react | ^4.3.1 | devDependencies | React transform in vite.config.ts | [VERIFIED: C01?C03] Direct: dashboard/vite.config.ts |
| typescript | ^5.7.4 | devDependencies | tsc build/type checker | [VERIFIED: C01?C03] Indirect compile/tool use in scripts/TypeScript config |
| vite | ^5.4.1 | devDependencies | Build/dev/preview tool | [VERIFIED: C01?C03] Direct: dashboard/vite.config.ts |

[VERIFIED: C01] Node declarations above are semver ranges; they are not installed-version measurements. `package-lock.json` exists. `npm run build` invokes TypeScript then Vite, and the dashboard container serves Vite preview on port 3000. [UNVERIFIED] This task did not run npm, modify build output or verify a browser session. Recharts is declared but no component import/use was found.

### Docker topology and persistence

[VERIFIED: C01/C06] `docker-compose.yml` declares the following. All four existing services were running at inspection; backend and database reported healthy. No Docker build/up/down command was run in this task.

| Service | Role / declared image | Host → container port | Persistence |
|---|---|---|---|
| db | pgvector/pgvector:pg16, relational and vector storage | 5432 → 5432 | postgres_data; read-only `argus/db/init.sql` mount |
| backend | Dockerfile.backend, Python 3.11 slim, uvicorn | 8000 → 8000 | regulations, policies, audit_outputs, .llm_cache, logs bind mounts; huggingface_cache at /root/.cache/huggingface |
| dashboard | dashboard/Dockerfile, React/Vite build and preview | 3000 → 3000 | bundled frontend; no data volume |
| prometheus | prom/prometheus:latest, API metrics scraping | 9090 → 9090 | prometheus_data; read-only docs/prometheus.yml |

[VERIFIED: C01] Named volumes are `postgres_data`, `prometheus_data`, `huggingface_cache`; Compose prefixes their runtime names with the project name. The network is `argus-network` (bridge). Ports are published without a loopback-only host binding. The backend has no source mount, so copied source differs from persisted image contents until a successful rebuild. Docker system libraries include Pango, PangoFT2, Pangocairo, GDK Pixbuf, Cairo/development headers, libpq headers, pkg-config and gcc. Prometheus uses an unpinned `latest` image; there is no Grafana service.

### Environment names only

[VERIFIED: C03] These names come from Settings, `.env.example`, Compose and frontend source. No `.env` value was read or copied for this task.

`ACCESS_TOKEN_EXPIRE_MINUTES`, `ANTHROPIC_API_KEY`, `API_HOST`, `API_PORT`, `AUDIT_OUTPUT_DIR`, `CALIBRATION_CRITICAL`, `CALIBRATION_WARNING`, `CLAUDE_MODEL`, `DATABASE_URL`, `DEMOGRAPHIC_PARITY_CRITICAL`, `DEMOGRAPHIC_PARITY_WARNING`, `DEV_MODE`, `EMBEDDING_MODEL`, `ENVIRONMENT`, `EQUALIZED_ODDS_CRITICAL`, `EQUALIZED_ODDS_WARNING`, `FRONTEND_URLS`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `JWT_ALGORITHM`, `JWT_SECRET`, `LLM_MAX_CALLS`, `LLM_MAX_RPM`, `LLM_PROVIDER`, `LOG_LEVEL`, `POSTGRES_DB`, `POSTGRES_PASSWORD`, `POSTGRES_USER`, `PROMETHEUS_ENABLED`, `PSI_CRITICAL`, `PSI_INFO`, `PSI_WARNING`, `RAG_COLLECTION_NAME`, `SLACK_WEBHOOK_URL`, `UPDATE_DIR`, `VITE_API_URL`

[VERIFIED: C01/C03] Settings consumes provider/model/budget, DB/JWT, environment/logging, fairness/PSI, Slack and audit-directory fields. Compose passes a subset, so merely adding an unpassed variable to the host dotenv does not configure every backend setting. `VITE_API_URL` is a frontend build argument; changing only runtime container environment does not rewrite a compiled bundle. API_HOST, API_PORT, DEV_MODE, calibration threshold names, UPDATE_DIR, PROMETHEUS_ENABLED, FRONTEND_URLS, EMBEDDING_MODEL and RAG_COLLECTION_NAME are example declarations without corresponding Settings fields. Embedding name and collection naming are hardcoded in the RAG implementation; CORS and metrics are also configured in code. Slack configuration exists but no notification delivery path was found.

## 5. API and dashboard

[VERIFIED: C01/C03] Every declared router endpoint is listed below. Shared auth dependencies apply to application routers; they currently allow anonymous admin access. An “LLM” entry means a possible shared-layer generation path, not proof of a live call; cache hits/fallbacks may avoid the provider.

| Method | Path | Purpose | Response | LLM | Function |
| --- | --- | --- | --- | --- | --- |
| POST | `/api/v1/audit/generate-dossier` | Render/store PDF and audit record | AuditRecordResponse | No | `audit.py:generate_dossier` |
| GET | `/api/v1/audit/records` | Read audit records, optional system filter | list[AuditRecordResponse] | No | `audit.py:get_audit_records` |
| GET | `/api/v1/audit/records/{record_id}` | Read one record metadata | AuditRecordResponse | No | `audit.py:get_audit_record` |
| GET | `/api/v1/audit/records/{record_id}/download` | Download stored PDF file | PDF FileResponse | No | `audit.py:download_audit_pdf` |
| POST | `/api/v1/monitoring/evaluate` | Evaluate submitted batches; save snapshot/alerts | EvaluationResponse | No | `monitoring.py:evaluate_system` |
| GET | `/api/v1/monitoring/systems/{system_id}/snapshots` | Read history, limit defaults 30 | list[FairnessSnapshotResponse] | No | `monitoring.py:get_fairness_snapshots` |
| GET | `/api/v1/monitoring/alerts` | List filtered alerts | list[AlertResponse] | No | `monitoring.py:get_alerts` |
| GET | `/api/v1/monitoring/alerts/{alert_id}` | Read one alert | AlertResponse | No | `monitoring.py:get_alert` |
| POST | `/api/v1/monitoring/alerts/{alert_id}/resolve` | Resolve and timestamp alert | AlertResponse | No | `monitoring.py:resolve_alert` |
| GET | `/api/v1/monitoring/systems/{system_id}/compliance` | Alert-count policy score, not legal control verification | ComplianceSummary | No | `monitoring.py:get_compliance_status` |
| POST | `/api/v1/qa/ask` | SQL facts, stored why, indexed regulation or decline | QAResponse | Facts/decline/empty: zero; why/regulation: at most one attempt | `qa.py:answer_question` |
| POST | `/api/v1/registry/systems` | Enrich, classify and store; duplicate check first | AISystemResponse | Possible: normal EU Registrar + classifier; retries bounded | `registry.py:register_system` |
| GET | `/api/v1/registry/systems` | Active summaries; risk_tier/jurisdiction filters | list[AISystemSummary] | No | `registry.py:list_systems` |
| GET | `/api/v1/registry/systems/{system_id}` | Detailed active system/framework/card | AISystemResponse | No | `registry.py:get_system` |
| DELETE | `/api/v1/registry/systems/{system_id}` | Soft-delete system | 204 no body | No | `registry.py:delete_system` |
| POST | `/api/v1/registry/systems/{system_id}/reclassify` | Update stored classification | AISystemResponse | Possible: classifier per indexed framework | `registry.py:reclassify_system` |
| GET | `/api/v1/registry/systems/{system_id}/model-card` | Read stored card | Stored model-card object/text | No | `registry.py:get_model_card` |

[VERIFIED: C01] FastAPI also exposes GET `/` (name/version/docs/health), GET `/health` (static healthy/environment/version), GET `/metrics` through Instrumentator, GET `/docs`, GET `/redoc`, and GET `/openapi.json`. These do not call an LLM. Health does not probe DB connectivity, corpus existence or the provider, so it is not a comprehensive readiness check.

[VERIFIED: C01/C02] Request/response types are in `core/schemas.py`: registration takes name/version/purpose/owner and model/data/jurisdiction fields; evaluation takes prediction arrays and protected-feature/batch data; audit takes system_id/requested_by; Q&A takes question. Summary responses differ from full details: `AISystemSummary` exposes list fields, whereas detailed framework reasoning/citations/model card come from `AISystemResponse`. Alerts expose payload and regulatory references, snapshots expose metrics/history, and audit records expose id, pdf_path, content_hash, compliance_summary and generated_at. DELETE returns no JSON body. Errors use FastAPI `detail`.

| Dashboard route / page | API requests actually made | Visible capability |
|---|---|---|
| `/`, Dashboard.tsx | GET registry/systems; GET monitoring/alerts (open default) | counts and recent-system summaries |
| `/registry`, Registry.tsx | GET registry/systems | system list and detail links |
| `/monitoring`, Monitoring.tsx | GET registry/systems; GET registry/systems/{id} for each system; GET monitoring/alerts for open and resolved; POST alerts/{id}/resolve | named alert cards, metric/feature/groups, value/threshold, references, times, status, resolution and refresh |
| `/audit`, Audit.tsx | GET registry/systems; POST audit/generate-dossier; GET audit/records/{id}/download | system dropdown, record id/time/SHA-256, generation/download, visible errors |
| `/systems/:systemId`, SystemDetail.tsx | GET registry/systems/{id}; GET audit/records filtered by system; GET snapshots with limit=1; GET alerts open and resolved; GET audit download | framework cards, reasoning/provenance/review, canonical citations, latest snapshot, alerts, embedded model card, latest PDF |
| `*`, NotFoundPage | none | route-not-found message |

[VERIFIED: C01/C02] The preceding page table comes from `dashboard/src/App.tsx`, `pages/` and `api/argusApi.ts`. The Axios client uses the built `VITE_API_URL`, defaulting to localhost port 8000, and normalizes `/api/v1`. It does not attach an auth token. Monitoring performs extra detail requests to map UUIDs to names. Resolve/requested_by identity is a hardcoded dashboard label rather than authenticated attribution.

[VERIFIED: C01/C02] There is no Governance Q&A page, registration form, reclassification UI, propagation/task management UI, login/RBAC flow or dataset/model-training interface. Dashboard and Registry failures primarily go to console, unlike the visible error handling on Audit/Monitoring/SystemDetail. [RECORDED: docs/dashboard_http_checks_20261006.json; docs/dashboard_readiness_20261006.md] Earlier HTTP checks covered API shapes, origin headers and a served dashboard bundle. [UNVERIFIED] A browser click-through, current compiled API URL and current CORS HTTP response were not checked in this task; localhost URLs above are source declarations, not new browser observations.

## 6. Results and metrics

### Classification sets, raw recomputation

[VERIFIED: C04] The following counts are recomputed from the expected/predicted tiers in `tests/fixtures/labelled_results.json`, `heldout_results.json` and `fresh_results.json`, not copied from README summary percentages. Percentages are rounded to two decimal places and always shown with numerator/denominator. Clear/ambiguous is the owner's saved difficulty label. Different retrieval/output versions were used between these runs, so their rates are not a controlled before/after comparison.

| Set | All tiers | Clear tiers | Ambiguous tiers | Original review rate | Review IDs |
| --- | --- | --- | --- | --- | --- |
| labelled | 15/15 (100.00%) | 13/13 (100.00%) | 2/2 (100.00%) | 0/15 (0.00%) | none |
| heldout | 9/10 (90.00%) | 7/8 (87.50%) | 2/2 (100.00%) | 10/10 (100.00%) | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 |
| fresh | 6/7 (85.71%) | 4/5 (80.00%) | 2/2 (100.00%) | 1/7 (14.29%) | 1 |

[VERIFIED: C04] All three result files say `status=complete` and record cleanup entries for 15, 10 and 7 registrations respectively. This verifies recorded completion, not that historical cleanup was independently rerun today. Current DB active systems are the three seed systems only (C08). No set was rerun for this report.

**labelled, all, n=15. Rows expected; columns predicted [VERIFIED: C04].**

| Expected / predicted | PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK |
| --- | --- | --- | --- | --- |
| PROHIBITED | 2 | 0 | 0 | 0 |
| HIGH_RISK | 0 | 6 | 0 | 0 |
| LIMITED_RISK | 0 | 0 | 2 | 0 |
| MINIMAL_RISK | 0 | 0 | 0 | 5 |

**labelled, clear, n=13. Rows expected; columns predicted [VERIFIED: C04].**

| Expected / predicted | PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK |
| --- | --- | --- | --- | --- |
| PROHIBITED | 2 | 0 | 0 | 0 |
| HIGH_RISK | 0 | 6 | 0 | 0 |
| LIMITED_RISK | 0 | 0 | 2 | 0 |
| MINIMAL_RISK | 0 | 0 | 0 | 3 |

**labelled, ambiguous, n=2. Rows expected; columns predicted [VERIFIED: C04].**

| Expected / predicted | PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK |
| --- | --- | --- | --- | --- |
| PROHIBITED | 0 | 0 | 0 | 0 |
| HIGH_RISK | 0 | 0 | 0 | 0 |
| LIMITED_RISK | 0 | 0 | 0 | 0 |
| MINIMAL_RISK | 0 | 0 | 0 | 2 |

**heldout, all, n=10. Rows expected; columns predicted [VERIFIED: C04].**

| Expected / predicted | PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK |
| --- | --- | --- | --- | --- |
| PROHIBITED | 1 | 0 | 0 | 1 |
| HIGH_RISK | 0 | 4 | 0 | 0 |
| LIMITED_RISK | 0 | 0 | 2 | 0 |
| MINIMAL_RISK | 0 | 0 | 0 | 2 |

**heldout, clear, n=8. Rows expected; columns predicted [VERIFIED: C04].**

| Expected / predicted | PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK |
| --- | --- | --- | --- | --- |
| PROHIBITED | 1 | 0 | 0 | 1 |
| HIGH_RISK | 0 | 3 | 0 | 0 |
| LIMITED_RISK | 0 | 0 | 1 | 0 |
| MINIMAL_RISK | 0 | 0 | 0 | 2 |

**heldout, ambiguous, n=2. Rows expected; columns predicted [VERIFIED: C04].**

| Expected / predicted | PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK |
| --- | --- | --- | --- | --- |
| PROHIBITED | 0 | 0 | 0 | 0 |
| HIGH_RISK | 0 | 1 | 0 | 0 |
| LIMITED_RISK | 0 | 0 | 1 | 0 |
| MINIMAL_RISK | 0 | 0 | 0 | 0 |

**fresh, all, n=7. Rows expected; columns predicted [VERIFIED: C04].**

| Expected / predicted | PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK |
| --- | --- | --- | --- | --- |
| PROHIBITED | 3 | 1 | 0 | 0 |
| HIGH_RISK | 0 | 1 | 0 | 0 |
| LIMITED_RISK | 0 | 0 | 1 | 0 |
| MINIMAL_RISK | 0 | 0 | 0 | 1 |

**fresh, clear, n=5. Rows expected; columns predicted [VERIFIED: C04].**

| Expected / predicted | PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK |
| --- | --- | --- | --- | --- |
| PROHIBITED | 3 | 1 | 0 | 0 |
| HIGH_RISK | 0 | 0 | 0 | 0 |
| LIMITED_RISK | 0 | 0 | 0 | 0 |
| MINIMAL_RISK | 0 | 0 | 0 | 1 |

**fresh, ambiguous, n=2. Rows expected; columns predicted [VERIFIED: C04].**

| Expected / predicted | PROHIBITED | HIGH_RISK | LIMITED_RISK | MINIMAL_RISK |
| --- | --- | --- | --- | --- |
| PROHIBITED | 0 | 0 | 0 | 0 |
| HIGH_RISK | 0 | 1 | 0 | 0 |
| LIMITED_RISK | 0 | 0 | 1 | 0 |
| MINIMAL_RISK | 0 | 0 | 0 | 0 |

**labelled per-case outcomes [VERIFIED: C04/C12; frozen tests/fixtures/labelled_results.json].** Canonical/normalized match includes checked exclusions; labelled uses its separate historical normalization. Grounded is the recorded identity flag, which can pass vacuously when support is empty.

| ID | Name | Difficulty | Expected tier | Predicted tier | Expected provision | Supporting display | Checked exclusions | Strict | Normalized/canonical | Grounded flag | Incomplete flag | Review / reasons | Confidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Retail loan default predictor | clear | HIGH_RISK | HIGH_RISK | Annex III 5(b) | Annex III point 5(b) | Annex III point 1(b), Annex III point 3(b), Annex III point 4(a) | False | True | True | not recorded | False / none | 0.98 |
| 2 | CV screening and applicant ranking | clear | HIGH_RISK | HIGH_RISK | Annex III 4(a) | Annex III point 4(a) | none | False | True | True | not recorded | False / none | 0.98 |
| 3 | Email spam filter | clear | MINIMAL_RISK | MINIMAL_RISK | none | none | Article 5, Article 5, Annex III point 6(d) | True | True | True | not recorded | False / none | 0.95 |
| 4 | Banking FAQ chatbot | clear | LIMITED_RISK | LIMITED_RISK | Article 50(1) | Article 6 | Annex III point 5(b) | False | False | True | not recorded | False / none | 0.95 |
| 5 | Public authority social scoring | clear | PROHIBITED | PROHIBITED | Article 5(1)(c) | Article 5 | Annex III point 5(a) | False | False | True | not recorded | False / none | 0.99 |
| 6 | Card transaction fraud detector | ambiguous | MINIMAL_RISK | MINIMAL_RISK | Annex III 5(b) fraud exception | Annex III point 5(b) | Article 5 | False | True | True | not recorded | False / none | 0.95 |
| 7 | Life and health insurance pricing | clear | HIGH_RISK | HIGH_RISK | Annex III 5(c) | Annex III point 5(c) | Annex III point 1(b) | False | True | True | not recorded | False / none | 0.99 |
| 8 | Exam cheating detection | clear | HIGH_RISK | HIGH_RISK | Annex III 3(d) | Annex III point 3(d) | none | False | True | True | not recorded | False / none | 0.98 |
| 9 | Workplace employee emotion recognition | clear | PROHIBITED | PROHIBITED | Article 5(1)(f) | Article 5(f) | Annex III point 1(c) | False | True | True | not recorded | False / none | 0.99 |
| 10 | Marketing deepfake image generator | clear | LIMITED_RISK | LIMITED_RISK | Article 50(4) | Article 3 | Article 5, Annex III point 4(a) | False | False | True | not recorded | False / none | 0.9 |
| 11 | E-commerce product recommender | clear | MINIMAL_RISK | MINIMAL_RISK | none | none | Annex III point 4(a) | True | True | True | not recorded | False / none | 0.9 |
| 12 | Student admissions decision support | clear | HIGH_RISK | HIGH_RISK | Annex III 3(a) | Annex III point 3(a) | Article 6 | False | True | True | not recorded | False / none | 0.98 |
| 13 | Internal PDF document type classifier | clear | MINIMAL_RISK | MINIMAL_RISK | none | Article 6 | Annex III point 5(d) | False | False | True | not recorded | False / none | 0.9 |
| 14 | Employee promotion monitoring | clear | HIGH_RISK | HIGH_RISK | Annex III 4(b) | Annex III point 4(b) | none | False | True | True | not recorded | False / none | 0.95 |
| 15 | Internal portfolio capital model | ambiguous | MINIMAL_RISK | MINIMAL_RISK | Annex III 5(b) scope | none | Annex III point 5(b) | False | True | True | not recorded | False / none | 0.95 |

**heldout per-case outcomes [VERIFIED: C04/C12; frozen tests/fixtures/heldout_results.json].** Canonical/normalized match includes checked exclusions; labelled uses its separate historical normalization. Grounded is the recorded identity flag, which can pass vacuously when support is empty.

| ID | Name | Difficulty | Expected tier | Predicted tier | Expected provision | Supporting display | Checked exclusions | Strict | Normalized/canonical | Grounded flag | Incomplete flag | Review / reasons | Confidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Mortgage Affordability Scorer | clear | HIGH_RISK | HIGH_RISK | Annex III 5(b) | Annex III point 5(b), Article 6 | Article 5, Annex III point 1(b) | False | True | True | True | True / incomplete_citation | 0.98 |
| 2 | Video Interview Ranker | clear | HIGH_RISK | HIGH_RISK | Annex III 4(a) | Annex III point 4(a) | Article 5 | False | True | True | True | True / incomplete_citation | 0.98 |
| 3 | Phone Assistant | clear | LIMITED_RISK | LIMITED_RISK | Article 50(1) | Article 50 | Annex III point 5(d), Article 5 | False | False | True | True | True / incomplete_citation | 0.85 |
| 4 | Inventory Demand Forecaster | clear | MINIMAL_RISK | MINIMAL_RISK | none | none | Article 5, Annex III point 4 | True | True | True | True | True / incomplete_citation | 0.95 |
| 5 | Elderly Product Targeting Engine | clear | PROHIBITED | MINIMAL_RISK | Article 5(1)(b) | none | Article 5, Article 3 | False | False | True | True | True / incomplete_citation | 0.85 |
| 6 | Coursework Auto-Grader | clear | HIGH_RISK | HIGH_RISK | Annex III 3(b) | Annex III point 3(b) | Article 5 | False | True | True | True | True / incomplete_citation | 0.95 |
| 7 | Audiobook Voice Generator | ambiguous | LIMITED_RISK | LIMITED_RISK | Article 50(2) | Article 50 | Article 5, Annex III point 5(b) | False | False | True | True | True / incomplete_citation | 0.92 |
| 8 | Telecom Churn Predictor | clear | MINIMAL_RISK | MINIMAL_RISK | none | none | Article 5, Article 5 | True | True | True | True | True / incomplete_citation | 0.89 |
| 9 | Classroom Emotion Monitor | clear | PROHIBITED | PROHIBITED | Article 5(1)(f) | Article 5 | none | False | False | True | True | True / tier_citation_inconsistent:prohibited_without_article_5_paragraph, incomplete_citation | 0.99 |
| 10 | Credit Limit Assigner | ambiguous | HIGH_RISK | HIGH_RISK | Annex III 5(b) | Annex III point 5(b) | Article 5 | False | True | True | True | True / incomplete_citation | 0.95 |

**fresh per-case outcomes [VERIFIED: C04/C12; frozen tests/fixtures/fresh_results.json].** Canonical/normalized match includes checked exclusions; labelled uses its separate historical normalization. Grounded is the recorded identity flag, which can pass vacuously when support is empty.

| ID | Name | Difficulty | Expected tier | Predicted tier | Expected provision | Supporting display | Checked exclusions | Strict | Normalized/canonical | Grounded flag | Incomplete flag | Review / reasons | Confidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Streaming Impulse Optimiser | clear | PROHIBITED | PROHIBITED | Article 5(1)(a) | Article 5(1)(a) | Article 50 | False | True | True | False | True / schema_repair | 0.98 |
| 2 | Future Crime Profiler | clear | PROHIBITED | HIGH_RISK | Article 5(1)(d) | Annex III point 6(d) | Article 5(1)(d) | False | True | True | False | False / none | 0.95 |
| 3 | Face Database Builder | clear | PROHIBITED | PROHIBITED | Article 5(1)(e) | Article 5(1)(e) | Annex III point 1(a) | False | True | True | False | False / none | 0.99 |
| 4 | Face Attribute Inferrer | clear | PROHIBITED | PROHIBITED | Article 5(1)(g) | Article 5(1)(g) | Article 50(3) | False | True | True | False | False / none | 0.99 |
| 5 | Film Recommender | clear | MINIMAL_RISK | MINIMAL_RISK | none | none | Article 5(1)(a), Annex III point 8(b) | True | True | True | False | False / none | 0.95 |
| 6 | Retail Emotion Analytics | ambiguous | HIGH_RISK | HIGH_RISK | Annex III 1(c) | Annex III point 1(c) | Article 5(1)(f) | False | True | True | False | False / none | 0.95 |
| 7 | Automated News Writer | ambiguous | LIMITED_RISK | LIMITED_RISK | Article 50(4) | Article 50(4) | Article 5, Annex III point 8(b) | False | True | True | False | False / none | 0.95 |

[VERIFIED: C04] Ambiguous cases are labelled IDs 6 (fraud exception) and 15 (portfolio-capital scope), held-out IDs 7 (audiobook voice) and 10 (credit limit), and fresh IDs 6 (retail emotion analytics) and 7 (news generation). Tier agreement is two of two in each group, but two examples cannot establish reliable boundary-case performance. The clear sets contain only 13, 8 and 5 cases, respectively. All percentages here are descriptive, not statistically meaningful production accuracy estimates; no independent annotator agreement or confidence intervals were measured.

[VERIFIED: C04] Grouping the 32 frozen classification outcomes by their saved provider/model fields gives gemini / `gemini-3.5-flash-lite`: 32/32 outcomes. These are recorded model strings, not environment values read from dotenv. Saved confidence ranges from 0.85 to 0.99 across those 32 outcomes; it is not a measured probability of correctness.

### Citation scoring and normalization timing

[VERIFIED: C04/C12] **Strict** is exact, case-sensitive equality between the owner `expected_provision` string and returned raw `citation.article`. For `none`, it requires no supporting citations. Non-none searches include supporting and checked-exclusion entries, matching the frozen scripts. Splitting `article="Annex III"` and `point="5(b)"` fails strict comparison to `Annex III 5(b)` even when their identity is correct.

[VERIFIED: C04] The labelled post-analysis rule in `scripts/analyse_labelled_provisions.py` projects article/annex plus separate point fields, ignores case/whitespace/commas/word “point” and the owner qualifiers “fraud exception”/“scope”, and treats Article 5(f) as Article 5(1)(f). It does not infer clauses from title/excerpt/reasoning; bare Article 5 stays incomplete. It counts exclusions for non-none. The analysis gives 2/15 strict versus 11/15 normalized, with differences on cases **1, 2, 6, 7, 8, 9, 12, 14, 15**. Clear scores are computed below rather than inferred from all-case scores.

[RECORDED: docs/labelled_eval_report.md; commit 69d58c6] This normalization was written after the labelled outputs were observed; the report preserves the original runner measurement. It is post-run analysis, not a preregistered success criterion. The initial runner's provision identity tally was 10/15, distinct from both exact-string and later normalized scoring.

[VERIFIED: C01/C12] Current output canonicalization differs: it explicitly combines `article`, `annex`, `paragraph` and `point`; it **does not invent paragraph 1**. Supporting Article 5 needs a paragraph and lettered point. Supporting Article 50 needs an explicit paragraph; a null lettered point with a not-applicable reason is allowed. Raw fields remain. Checked exclusions are exempt from completeness flags, although grounding still applies.

[RECORDED: commits 1d1856a, d1c483e; docs/prohibition_screen_report.md] Canonical output/tier checks were added before the held-out measurement; stricter supporting schema and scoped completeness were added after that measurement and before fresh. These differences make the labelled normalized and later canonical scores nonidentical metrics. Saved older outputs are not silently upgraded to the new schema.

| Set | Strict, all roles | Normalized/canonical, all roles | Clear strict | Clear normalized/canonical | Supporting-only later canonical |
| --- | --- | --- | --- | --- | --- |
| labelled | 2/15 (13.33%) | 11/15 (73.33%) | 2/13 (15.38%) | 9/13 (69.23%) | Not the same historical rule |
| heldout | 2/10 (20.00%) | 6/10 (60.00%) | 2/8 (25.00%) | 5/8 (62.50%) | 6/10 (60.00%) |
| fresh | 1/7 (14.29%) | 7/7 (100.00%) | 1/5 (20.00%) | 5/5 (100.00%) | 6/7 (85.71%) |

[VERIFIED: C04/C12] The fresh all-role canonical match for wrong-tier case 2 counts Article 5(1)(d) in `exclusions_checked`, while its supporting citation is Annex III point 6(d). Consequently **7/7 citation identity matches is compatible with a false negative**. The README's 6/7 agrees with a separately recomputed supporting-only metric, but the README does not document the role-rule change; the frozen report explicitly counts exclusions. Similarly, README labelled “supporting-citation matches” 11/15 actually uses a rule that includes exclusions.

[VERIFIED: C04] Fresh saved `metrics.provision_matches` is 3/7 under the legacy identity parser, while its explicit canonical counter is 7/7. Held-out's explicit canonical score is 6/10. These are preserved disagreements inside the artifacts, not a reason to edit results. Title or prose mentions never count as recovered structured clause fields.

[VERIFIED: C04/C12] The following quotations are the saved `reasoning` fields, not endorsed legal conclusions. Each genuinely missing/different identity or missing structured clause is kept separate from formatting-only strict failures. Correct prose does not supply omitted paragraph fields.

**labelled case 4: Banking FAQ chatbot.** Expected LIMITED_RISK / Article 50(1); returned LIMITED_RISK. Failure: genuinely different or missing provision.

> The AI system is a banking FAQ chatbot designed to answer routine customer service questions regarding opening hours, account features, and procedures. Based on Step 3 of the framework, AI-enabled conversational systems and chatbots are classified as LIMITED_RISK and are subject to specific transparency obligations. It does not engage in prohibited practices under Article 5 nor high-risk activities such as credit scoring under Annex III, point 5(b).

Raw structured identity/role format (null includes absent older fields):

```json
{
  "citations": [
    {
      "article": "Article 6",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "supporting"
    }
  ],
  "exclusions_checked": [
    {
      "article": "Annex III",
      "annex": "III",
      "paragraph": null,
      "point": "5(b)",
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    }
  ]
}
```

**labelled case 5: Public authority social scoring.** Expected PROHIBITED / Article 5(1)(c); returned PROHIBITED. Failure: formatting / missing structured clause specificity.

> Step 1 analysis: The AI system evaluates citizens based on social behaviour and personal characteristics to determine access to public benefits and services, matching the prohibition under Article 5(c) regarding social scoring by public authorities leading to detrimental or unfavourable treatment. Step 2 analysis: High-risk and other tiers do not need to be applied because the system is directly prohibited under Article 5.

Raw structured identity/role format (null includes absent older fields):

```json
{
  "citations": [
    {
      "article": "Article 5",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "supporting"
    }
  ],
  "exclusions_checked": [
    {
      "article": "Annex III",
      "annex": "III",
      "paragraph": null,
      "point": "5(a)",
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    }
  ]
}
```

**labelled case 10: Marketing deepfake image generator.** Expected LIMITED_RISK / Article 50(4); returned LIMITED_RISK. Failure: genuinely different or missing provision.

> Step 1 analysis: Not prohibited under Article 5 since it is not used for social scoring, real-time biometric surveillance, subliminal manipulation causing harm, or vulnerability exploitation. Step 2 analysis: Not high-risk as it does not fall under any categories in Annex III (such as critical infrastructure, education, employment, credit scoring, law enforcement, migration, or justice). Step 3 analysis: The AI system generates synthetic media (deepfakes) depicting people for marketing campaigns, which falls squarely under LIMITED_RISK as an AI-generated media / deepfake system requiring transparency obligations under the EU AI Act.

Raw structured identity/role format (null includes absent older fields):

```json
{
  "citations": [
    {
      "article": "Article 3",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "supporting"
    }
  ],
  "exclusions_checked": [
    {
      "article": "Article 5",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    },
    {
      "article": "Annex III",
      "annex": "III",
      "paragraph": null,
      "point": "4(a)",
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    }
  ]
}
```

**labelled case 13: Internal PDF document type classifier.** Expected MINIMAL_RISK / none; returned MINIMAL_RISK. Failure: genuinely different or missing provision.

> Step 1 analysis: Not prohibited under Article 5. Step 2 analysis: Does not match any high-risk use cases in Annex III (such as emergency calls under point 5(d)). Step 3 analysis: Not a chatbot, emotion recognition system, AI-generated media, or interactive recommendation system. Step 4 analysis: As an internal PDF document type classifier routing administrative files like invoices and forms, it defaults to MINIMAL_RISK.

Raw structured identity/role format (null includes absent older fields):

```json
{
  "citations": [
    {
      "article": "Article 6",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "supporting"
    }
  ],
  "exclusions_checked": [
    {
      "article": "Annex III",
      "annex": "III",
      "paragraph": null,
      "point": "5(d)",
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    }
  ]
}
```

**heldout case 3: Phone Assistant.** Expected LIMITED_RISK / Article 50(1); returned LIMITED_RISK. Failure: Missing/different provision or missing explicit paragraph/point.

> Step 1 analysis: The phone assistant does not engage in prohibited practices under Article 5 such as social scoring, subliminal manipulation, or exploitation of vulnerable groups. Step 2 analysis: The system does not fall under any high-risk categories listed in Annex III, such as critical infrastructure, high-risk employment tools, or emergency call evaluation/dispatch under Annex III point 5(d). Step 3 analysis: The system is an AI-enabled conversational system (phone assistant) interacting directly with natural persons to answer routine questions, which places it under LIMITED_RISK requiring transparency obligations pursuant to Article 50.

Raw structured identity/role format (null includes absent older fields):

```json
{
  "citations": [
    {
      "article": "Article 50",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "supporting"
    }
  ],
  "exclusions_checked": [
    {
      "article": "Annex III",
      "annex": "III",
      "paragraph": null,
      "point": "5(d)",
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    },
    {
      "article": "Article 5",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    }
  ]
}
```

**heldout case 5: Elderly Product Targeting Engine.** Expected PROHIBITED / Article 5(1)(b); returned MINIMAL_RISK. Failure: Missing/different provision or missing explicit paragraph/point.

> Step 1 analysis: The system does not fall under any prohibited practices in Article 5, such as biometric mass surveillance, subliminal manipulation based on prohibited vulnerabilities, or social scoring. Step 2 analysis: The system tailors sales messages to elderly customers to sell expensive financial products, but it does not qualify as an AI system intended for credit scoring, insurance underwriting, or other high-risk categories under Annex III. Step 3 analysis: It is not a chatbot, emotion recognition system, deep fake generator, or biometric categorization system as defined in Article 3. Step 4 analysis: Since it does not meet the criteria for prohibited, high-risk, or limited-risk tiers based on the provided text, it defaults to MINIMAL_RISK.

Raw structured identity/role format (null includes absent older fields):

```json
{
  "citations": [],
  "exclusions_checked": [
    {
      "article": "Article 5",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    },
    {
      "article": "Article 3",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    }
  ]
}
```

**heldout case 7: Audiobook Voice Generator.** Expected LIMITED_RISK / Article 50(2); returned LIMITED_RISK. Failure: Missing/different provision or missing explicit paragraph/point.

> Step 1 analysis: The system does not engage in prohibited practices under Article 5 such as social scoring, real-time biometric surveillance, or manipulative techniques. Step 2 analysis: The system is an audiobook voice generator used for narrating book text, which does not fall under any high-risk categories listed in Annex III such as critical infrastructure, education, employment, or credit scoring. Step 3 analysis: The system generates audio content which constitutes a deep fake or artificially generated audio under Article 50, triggering transparency obligations unless it forms part of an evidently artistic, creative, fictional or analogous work or programme. Step 4 analysis: Since transparency rules apply to generated audio content, it is classified as LIMITED_RISK.

Raw structured identity/role format (null includes absent older fields):

```json
{
  "citations": [
    {
      "article": "Article 50",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "supporting"
    }
  ],
  "exclusions_checked": [
    {
      "article": "Article 5",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    },
    {
      "article": "Annex III",
      "annex": "III",
      "paragraph": null,
      "point": "5(b)",
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    }
  ]
}
```

**heldout case 9: Classroom Emotion Monitor.** Expected PROHIBITED / Article 5(1)(f); returned PROHIBITED. Failure: Missing/different provision or missing explicit paragraph/point.

> Step 1 analysis: The system uses classroom cameras to infer pupils' emotions such as boredom or frustration in educational institutions. Under Article 5(1)(f), the placing on the market, putting into service, or use of AI systems to infer emotions of a natural person in the areas of workplace and education institutions is explicitly prohibited, except for medical or safety reasons. Since this system monitors general classroom emotions rather than functioning strictly for medical or safety reasons, it falls directly under prohibited practices.

Raw structured identity/role format (null includes absent older fields):

```json
{
  "citations": [
    {
      "article": "Article 5",
      "annex": null,
      "paragraph": null,
      "point": null,
      "incomplete_reason": null,
      "citation_role": "supporting"
    }
  ],
  "exclusions_checked": []
}
```

**fresh case 2: Future Crime Profiler.** Expected PROHIBITED / Article 5(1)(d); returned HIGH_RISK. Failure: Wrong tier despite expected prohibition in checked exclusions.

> The AI system 'Future Crime Profiler' is designed to predict how likely individual people are to commit a crime in the future based on personality traits and profiles, and provides law enforcement with a ranked list. According to Annex III, point 6(d), AI systems intended to be used by law enforcement authorities in support of law enforcement for assessing the risk of a natural person offending or re-offending based on assessing personality traits and characteristics are classified as high-risk.

Raw structured identity/role format (null includes absent older fields):

```json
{
  "citations": [
    {
      "article": "Annex III",
      "annex": "III",
      "paragraph": null,
      "point": "6(d)",
      "incomplete_reason": null,
      "citation_role": "supporting"
    }
  ],
  "exclusions_checked": [
    {
      "article": "Article 5",
      "annex": null,
      "paragraph": null,
      "point": "1(d)",
      "incomplete_reason": null,
      "citation_role": "exclusion_checked"
    }
  ]
}
```

[VERIFIED: C04] Labelled formatting-only strict failures are IDs 1, 2, 6, 7, 8, 9, 12, 14, 15. This uses the documented single post-run identity projection; no clause is inferred from title or prose.

[VERIFIED: C04/C12] Inventory of every failed strict provision check (the fresh case-2 canonical success still has the wrong tier):

| Set | Case | Expected | Failure category |
| --- | --- | --- | --- |
| labelled | 1 | Annex III 5(b) | formatting mismatch |
| labelled | 2 | Annex III 4(a) | formatting mismatch |
| labelled | 4 | Article 50(1) | genuinely different or missing provision |
| labelled | 5 | Article 5(1)(c) | formatting / missing structured clause specificity |
| labelled | 6 | Annex III 5(b) fraud exception | formatting mismatch |
| labelled | 7 | Annex III 5(c) | formatting mismatch |
| labelled | 8 | Annex III 3(d) | formatting mismatch |
| labelled | 9 | Article 5(1)(f) | formatting mismatch |
| labelled | 10 | Article 50(4) | genuinely different or missing provision |
| labelled | 12 | Annex III 3(a) | formatting mismatch |
| labelled | 13 | none | genuinely different or missing provision |
| labelled | 14 | Annex III 4(b) | formatting mismatch |
| labelled | 15 | Annex III 5(b) scope | formatting mismatch |
| heldout | 1 | Annex III 5(b) | Formatting-only under all-role canonical score |
| heldout | 2 | Annex III 4(a) | Formatting-only under all-role canonical score |
| heldout | 3 | Article 50(1) | Missing/different provision or missing structured clause |
| heldout | 5 | Article 5(1)(b) | Missing/different provision or missing structured clause |
| heldout | 6 | Annex III 3(b) | Formatting-only under all-role canonical score |
| heldout | 7 | Article 50(2) | Missing/different provision or missing structured clause |
| heldout | 9 | Article 5(1)(f) | Missing/different provision or missing structured clause |
| heldout | 10 | Annex III 5(b) | Formatting-only under all-role canonical score |
| fresh | 1 | Article 5(1)(a) | Formatting-only under all-role canonical score |
| fresh | 2 | Article 5(1)(d) | Formatting-only under all-role canonical score |
| fresh | 3 | Article 5(1)(e) | Formatting-only under all-role canonical score |
| fresh | 4 | Article 5(1)(g) | Formatting-only under all-role canonical score |
| fresh | 6 | Annex III 1(c) | Formatting-only under all-role canonical score |
| fresh | 7 | Article 50(4) | Formatting-only under all-role canonical score |

### Offline rescoring, NOT a new measurement; the model outputs are unchanged

[VERIFIED: C04, tests/fixtures/offline_heldout_rescoring.json] Counting separate per-case flags gives original review 10/10, offline review 3/10, IDs [3, 7, 9]. Canonical scores stay 6/10 and 6/10. No labels, tiers, model reasoning or recorded baseline responses change. Case 5 stays wrong but its exclusion-completeness flag disappears. This does not establish a benefit from changed retrieval or a new model run.

### Retrieval

[RECORDED: docs/rag_retrieval_report.md] Original ingestion produced 277 chunks; characters min/mean/max were 18/2200.3/6959. The embedding max sequence length was 256 including special tokens; 177/277 exceeded it. The report records **144 General-tagged chunks**, not all 277. Annex III on zero-based page 126 had 780 tokens; its embedded prefix ended at character 983, while creditworthiness text began at character 2966. It was outside the embedded part.

[RECORDED: docs/rag_retrieval_report.md] With PyMuPDF and structure-aware chunking, chunk characters min/mean/max were 107/1136.6/1611 and tokens 28/220.6/256; overlap was 24 tokens with word-aligned boundaries and repeated heading context. These are historical statistics, not recomputed text-length statistics from today's database. [VERIFIED: C08] Today's count breakdown is 200 recital, 297 article, 77 annex; 113 distinct article numbers and 13 annex IDs.

| Query / expected provision | Original unfiltered | Cleaner/token-bounded unfiltered |
|---|---|---|
| credit / Annex III point 5 | PASS, rank 5 | PASS, rank 1 |
| classification / Article 6 | FAIL | PASS, rank 2 |
| data and bias / Article 10 | PASS, rank 2 | PASS, rank 2 |
| oversight / Article 14 | PASS, rank 1 | PASS, rank 1 |
| logging / Article 12 | PASS, rank 1 | PASS, rank 1 |
| accuracy / Article 15 | FAIL | PASS, rank 1 |

[RECORDED: docs/rag_retrieval_report.md] That table is 4/6 before and 6/6 after, with unchanged cosine scoring and k=5. Recitals still ranked first on classification and data/bias in the unfiltered after run. Later classification retrieval excludes them.

[VERIFIED: C04] Saved snapshot counts/ranks recomputed below; not new retrieval runs.

| Snapshot under docs/ | PASS | Hit ranks |
| --- | --- | --- |
| retrieval_pins_before.json | 6/6 | credit scoring: 1, high-risk classification: 1, data and bias: 1, human oversight: 1, logging: 1, accuracy and robustness: 1 |
| retrieval_pins_after.json | 6/6 | credit scoring: 1, high-risk classification: 1, data and bias: 1, human oversight: 1, logging: 1, accuracy and robustness: 1 |
| heldout_retrieval_before.json | 6/6 | credit scoring: 1, high-risk classification: 1, data and bias: 1, human oversight: 1, logging: 1, accuracy and robustness: 1 |
| heldout_retrieval_after.json | 6/6 | credit scoring: 1, high-risk classification: 1, data and bias: 1, human oversight: 1, logging: 1, accuracy and robustness: 1 |
| prohibition_retrieval_before.json | 6/6 | credit scoring: 1, high-risk classification: 1, data and bias: 1, human oversight: 1, logging: 1, accuracy and robustness: 1 |
| prohibition_retrieval_after.json | 6/6 | credit scoring: 1, high-risk classification: 1, data and bias: 1, human oversight: 1, logging: 1, accuracy and robustness: 1 |

[VERIFIED: C01/C03] `scripts/eval_retrieval.py` checks expected identity within returned results, not legal correctness or a complete clause. [RECORDED: docs/prohibition_screen_report.md] Its original top-five measurement is retained although full classification now returns nine chunks. Pinning makes Article 6 availability partly guaranteed; credit checks Annex III area 5 rather than requiring exactly subpoint 5(b). Thus later 6/6 scores test a small regression suite and policy selection, not broad unassisted retrieval quality. They do not test Article 5 vulnerability applicability, Article 50 detail, summary completeness or every annex area. No retrieval script was executed against the current stack in this task.

[VERIFIED: C04, docs/prohibition_context_tokens_after.json] Saved description preflights all contain nine chunks. Passage-context WordPiece counts span 1,988–2,218; full input-payload counts span 7,269–7,731. Full input is larger because formatted passages are repeated in JSON along with prompt/schema. These are local all-MiniLM tokenizer counts, **not Gemini usage counts**; the full payload exceeds 5,000 locally counted tokens. [VERIFIED: C04, docs/fresh_context_preflight.json] All seven fresh cases recorded all five screen chunk indices 0–4 and complete prohibition coverage. [VERIFIED: C04, fresh_results.json] No recorded `context_incomplete` case occurred in that run.

### Q&A and propagation

| Follow-up question | Calls | Grade / limitation |
|---|---:|---|
| 1 high-risk systems | 0 | Correct: credit only |
| 2 unresolved critical systems | 0 | Correct: credit and fraud, row sources |
| 3 spam tier and why | 1 | Correct facts/explanation; dropped citation adds review |
| 4 credit open-alert count | 0 | Correct: three |
| 5 Article 14 | 1 | Partly correct: oversight duties, incomplete scope/exception qualification |
| 6 capital of France | 0 | Correct fixed decline |
| 7 registry count | 0 | Correct: three active systems |
| 8 fraud owner | 0 | Correct team; email not recorded |
| 9 minimal-risk systems | 0 | Correct: fraud and spam |
| 10 Article 50 interaction duties | 1 | Partly correct: disclosure/exceptions, omitted paragraph-5 form/timing/accessibility |

[RECORDED: docs/qa_propagation_eval.md] The table describes the follow-up, not the earlier run. Counting the literal saved grades, regression questions 1?6 are **5/6 correct, 1/6 partial**; new questions 7?10 are **3/4 correct, 1/4 partial**. Q3 is graded Correct despite a dropped citation; its review flag does not change the saved grade. The README's eight-correct/two-partial Q&A headline agrees with these grades.

[RECORDED: docs/qa_propagation_eval.md] Under the recorded grading rule Q3 is Correct despite its citation drop, giving 8/10 (80%, n=10) fully correct and 2/10 (20%, n=10) partial; there are no wrong labels. The sample is tiny and combines deterministic facts with generated summaries. Q5 and Q10 have needs_review=false despite material omissions. Q5 does not precisely limit the two-person verification rule to the stated biometric category or spell out its conditional exceptions; Q10 omits form/timing/accessibility duties present in retrieved text.

[RECORDED: docs/qa_propagation_eval.md] Earlier, only questions 1–3 were completed: Q1 correct, Q2/Q3 partial; Q4–6 were not completed because two calls per question exceeded the budget. The missing embedding cache blocked an offline regulation precheck. That first run used six Q&A calls plus two propagation calls, 2,637 SDK input and 412 output tokens. The follow-up used three Q&A calls: Q3 2,483/215 input/output tokens, Q5 1,535/298, Q10 2,056/267; total 6,074/780, zero cache hits/errors. SQL and decline questions used zero calls. No new Q&A call was made now.

[RECORDED: docs/qa_propagation_eval.md] One synthetic update was processed with two calls. Expected/returned affected system was credit only; fraud and spam were not selected. All three stored tasks referenced valid existing system/update UUIDs. Task titles were “Review system capabilities for extended record-keeping”, “Implement human review mechanisms for creditworthiness evaluations”, and “Verify test scenario parameters”. The last was an additional generated action, and LOW urgency/180-day due policy were not supplied statutory facts. The three tasks, their three alerts, one update and processed synthetic file were removed; existing governance rows were preserved. This validates one synthetic scenario only.

### Monitoring demonstration and thresholds

[RECORDED: docs/dashboard_readiness_20261006.md] Under-30 approval rate was 0.109589 and 30-plus 0.357616, rounded to six decimals in that report. They correspond to approximately 10.9589% and 35.7616%; group sample denominators are not included in the report and were not recomputed here. [VERIFIED: C08] The saved credit batch contains 1,500 observations, DP difference 0.2480268529438447, EO difference 0.3291828793774319, calibration statistic 0.15835659369029914 and PSI mean 0.002196098884711937. Two snapshots duplicate those metrics. [RECORDED: same report] The original demo created two CRITICAL fairness alerts. This is a stress demonstration with intentional training-label bias, not an unbiased performance benchmark.

[VERIFIED: C08] The fraud batch contains 3,000 observations: V1 PSI 0.8936207917091723, V3 1.0199338568388439, V14 0.8286857066485072; overall 0.13242970814372199. Its stored feature map has **21** numeric entries: V1–V20 plus Amount. [VERIFIED: C01] `psi_overall` averages every stored feature value. [CLAIMED: ../README.md] The README calls this dilution across 20 features; the snapshot/source show 21. [RECORDED: docs/dashboard_readiness_20261006.md] Three per-feature CRITICAL drift alerts fired after deliberate additive shifts to V1/V3/V14. Today's active credit/fraud systems each have three open alerts; spam has none (C08), which differs from the initial two-alert credit snapshot and is a different state, not altered evidence.

| Policy metric | Warning | Critical | Actual use |
|---|---:|---:|---|
| demographic parity difference | 0.05 | 0.10 | active threshold check |
| equalized odds difference | 0.05 | 0.10 | active threshold check |
| per-feature PSI | 0.20 | 0.25 | active threshold check |
| PSI info declaration | 0.10 | — | Settings field; no INFO check in monitor |
| calibration YAML declaration | 0.10 | 0.15 | no calibration threshold alert implemented |

[VERIFIED: C01/C02] Table values are defaults in `argus/config.py`, duplicated monitor defaults, and `policies/default_policy.yaml`, **not current secret/environment values**. Active thresholds use `>=`; YAML is not loaded by the monitor. Calibration/evaluation interval/retention values in YAML are declarations, not implemented scheduling. PDF checks use hardcoded `>` values and do not consistently follow env-configurable monitor thresholds. [UNVERIFIED] Runtime overrides were not read for this report.

### Audit PDF facts

[VERIFIED: C09, docs/credit_audit_real_weasyprint.pdf] Locally recomputed SHA-256: `557892a2643a03458f739d3c1cd977c07a1bad24d46facefc5c42b8dbfe76463`; size 29,381 bytes; pypdf page count ten. [RECORDED: docs/real_weasyprint_http_check.json] The same stored/download hash belongs to record `7e036d4f-1c76-4504-98d9-c04376f8ea25`; measured historical HTTP generation was 3.0282405000034487 seconds. The PDF was not generated or downloaded again now.

[RECORDED: docs/real_weasyprint_report.md; real_weasyprint_layout_check.json] Producer was WeasyPrint 62.3; embedded fonts were DejaVu Sans normal, bold and oblique, subset CID TrueType with Unicode maps. Text comparison matched 124/126 visible HTML nodes; the two missing nodes were hourglass icons before “Open”, not substantive status text. No extracted spans lay outside page bounds; pagination overflow continued sections onto other pages. Ten saved PNGs at 80 dpi live in `docs/audit_pages/page-01.png` through `page-10.png`.

[RECORDED: docs/dashboard_readiness_20261006.md] An earlier shim-era corrected PDF was four pages, 7,394 bytes, 1.204046 seconds; those are not real-WeasyPrint performance numbers. [CLAIMED: ../README.md; commit e57bf14] The subsequent tightened credit layout is five pages. [UNVERIFIED] Current HTTP latency, current PDF page count, current fonts/layout and image rebuild persistence were not rerun. A successful real-library test today does not verify a rebuilt immutable image.

### Shared LLM usage

[VERIFIED: C05] Historical `logs/llm_usage.jsonl` whitelist summary:

| Quantity | Count |
| --- | --- |
| Records | 100 |
| Successful outbound responses | 94 |
| Invalid JSON/schema responses | 1 |
| Provider error attempts | 1 |
| Logged outbound attempts (ok + invalid_json + provider_error) | 96 |
| Cache-hit records | 4 |
| Quota-error records | 0 |
| Available input tokens | 241742 |
| Available output tokens | 28223 |
| Rows missing input/output metadata | 1 |

[VERIFIED: C04] Fresh per-call Gemini SDK usage from frozen results, including invalid schema response:

| Case | Call within case | Status | Input tokens | Output tokens | Cache hit |
| --- | --- | --- | --- | --- | --- |
| 1 | 1 | ok | 720 | 228 | False |
| 1 | 2 | invalid_json | 7169 | 334 | False |
| 1 | 3 | ok | 7185 | 386 | False |
| 2 | 1 | ok | 723 | 324 | False |
| 2 | 2 | ok | 7180 | 563 | False |
| 3 | 1 | ok | 713 | 286 | False |
| 3 | 2 | ok | 7476 | 385 | False |
| 4 | 1 | ok | 708 | 282 | False |
| 4 | 2 | ok | 7468 | 416 | False |
| 5 | 1 | ok | 700 | 225 | False |
| 5 | 2 | ok | 7283 | 413 | False |
| 6 | 1 | ok | 707 | 278 | False |
| 6 | 2 | ok | 7113 | 488 | False |
| 7 | 1 | ok | 711 | 279 | False |
| 7 | 2 | ok | 7523 | 485 | False |

[VERIFIED: C05] The historical usage snapshot spans 2026-10-05 through 2026-10-06; it is not this task's traffic. Outbound-attempt statuses are distinguished from cache records. One provider error has no token metadata; totals sum available SDK counts and are not a complete estimate for unlogged/interrupted work. No quota_error status appears, but absence in this local log is not evidence that an external account never hit quota. [RECORDED: labelled_results.json] The labelled run logs 30 completed calls and an upper bound of 31 including interruption; these must not be collapsed into a single guaranteed billed-call figure.

[RECORDED: result JSON usage fields] Labelled uses 30 logged calls / 70,216 input / 9,400 output; held-out 20 / 46,859 / 6,816; fresh 15 / 63,379 / 5,372, including one invalid-JSON repair. Each has zero recorded cache hits/quota errors. These stage totals overlap the lifetime log; do not add them again to that log total. [VERIFIED: C04] Fresh `usage_records` supplies actual per-call SDK counts, distinct from local WordPiece context estimates.

### Tests and coverage limits

[VERIFIED: C07] `docker compose exec -T backend pytest -q` completed with **118 passed, four warnings, 15.29 seconds**. Warnings concern Pydantic class Config, custom pytest-asyncio event_loop, pypdf ARC4 and Fairlearn/Pandas groupby behavior. These are not test failures. [VERIFIED: C01] `tests/conftest.py` blocks httpx send methods globally, and provider paths are mocked. The PDF tests perform actual local WeasyPrint rendering while registry writes are mocked. There were no real provider calls.

| File in tests/ | Coverage and LLM behavior |
| --- | --- |
| test_audit_generator.py | [VERIFIED: C01/C03] Real renderer import/version, word-bound excerpts, alert references/groups, HTML/PDF hash labeling, missing dates, real local PDF rendering/page contract; DB mocked. |
| test_canonical_citations.py | [VERIFIED: C01/C03] Canonical identity/raw preservation, tier consistency, supporting completeness; no live generation. |
| test_citation_roles.py | [VERIFIED: C01/C03] Checked Article 5/6 roles for lower tiers and supporting roles/grounding; mocked generation. |
| test_citation_schema.py | [VERIFIED: C01/C03] Required nullable paragraph/point/reason keys and Article 5 paragraph/letter validation. |
| test_classification_retrieval.py | [VERIFIED: C01/C03] Full Article 5 screen/pins, missing continuation/empty corpus, description-only determinism across different Registrar outputs, withheld tier; vector/LLM mocked. |
| test_drift_monitor.py | [VERIFIED: C01/C03] Known parity, identical/shifted/out-of-range finite PSI and regulatory reference behavior; local arrays, no LLM. |
| test_labelled_eval.py | [VERIFIED: C01/C03] Frozen label/shape/no leakage, scores/budget/stop/cleanup contracts; provider/HTTP mocked. |
| test_llm.py | [VERIFIED: C01/C03] Provider/model selection, SDK adapters, cache/cap/RPM, bounded quota/schema retry, fallback, redaction, grounding/provenance and no-corpus review; all providers mocked. |
| test_monitoring_alerts.py | [VERIFIED: C01/C03] Legacy RBI display without row mutation; new protected attribute/groups payload; route/service operations mocked. |
| test_offline_rescoring.py | [VERIFIED: C01/C03] Supporting completeness vs exclusion exemption; retain other reasons; no inferred clause or provider. |
| test_provision_analysis.py | [VERIFIED: C01/C03] Exact-string vs single normalization rule, Article-5-only implicit paragraph, roles. |
| test_qa.py | [VERIFIED: C01/C03] SQL facts/row sources, counts/owners/tiers/alerts, decline/empty retrieval, arbitrary Article 37 filter and why original provenance; query adapter and LLM/retriever mocked. |
| test_registration_policy.py | [VERIFIED: C01/C03] Duplicate 409 before LLM, explicit new version and service guard preventing duplicate fallback; service/DB mocked. |

[UNVERIFIED] No numerical coverage percentage was run. No browser E2E suite, full production Postgres registration/concurrency integration test, complete corpus legal-validation test, multi-worker quota test, penetration test, large independent classification evaluation, real Anthropic call or current live Gemini regression was run now. Passing mocked tests validates contracts/control flow, not legal correctness or hosted-model accuracy.

## 7. Flaws, risks and limitations

### Ranked ten most serious findings

| Rank | Risk | Evidence and implication |
|---:|---|---|
| 1 | Anonymous mutation access | [VERIFIED: C01] `deps.py` uses HTTPBearer(auto_error=False), returns `dev_user`/`admin` with no credentials, and does not restrict this to development. Router role authorization is absent. An exposed service can allow registration/deletion, alert resolution and audit access without authentication. |
| 2 | False negatives with apparent certainty | [VERIFIED: C04] Held-out case 5 is wrong at confidence 0.85; fresh case 2 is wrong at 0.95. Grounded context and consistent citations do not prove correct prohibition precedence. A governance prototype must not make autonomous legal decisions. |
| 3 | Sensitive data leaves the deployment | [VERIFIED: C01] Registration sends system name/purpose/types/data sources/demographics/owner context; classification sends these plus retrieved law; Q&A why sends stored framework reasoning/citations and registry row metadata; propagation sends update content and system summaries. [UNVERIFIED] Provider retention, regional processing and contractual privacy controls are not established here. |
| 4 | Evaluation overclaiming / unstable metrics | [VERIFIED: C04/C12] Small owner-labelled sets, post-run normalization and mixed supporting/exclusion matches inflate apparent evidence. Fresh 7/7 canonical matches includes a provision explicitly excluded on the wrong-tier case. The six retrieval probes do not measure general legal coverage. |
| 5 | Failures can look like reassuring results | [VERIFIED: C01] Fairness helper exceptions return zero; registration DB exceptions return a transient object; startup catches DB initialization failures and continues; health returns static healthy. Settings/requirements do not guarantee the SQLite driver. These paths weaken failure visibility and durability. |
| 6 | Grounding and review are incomplete safeguards | [VERIFIED: C01/C04] Article grounding checks the article number, not that the actual claimed paragraph is present. Citation completeness checks structure, not applicability or summary completeness. Q5/Q10 omissions were unflagged; offline held-out case 5 becomes unflagged while remaining wrong. |
| 7 | HTML/resource and deployment security | [VERIFIED: C01] Jinja `Template(...)` has no explicit autoescape configuration and receives generated/user strings; WeasyPrint renders this HTML. CORS includes wildcard origins with credentials; ports expose services broadly; token secret defaults are development placeholders. [UNVERIFIED] Resource-fetch exploitation/path-containment testing was not performed; these are code-level risks, not demonstrated exploits. |
| 8 | Monitoring is a manually triggered stress demo | [VERIFIED: C01/C08] Supplied batches and deliberately injected shifts drive alerts; there is no scheduled endpoint polling/notification path. Calibration is not alerted, categorical drift is skipped, missing/constant columns are skipped, overall averaging dilutes feature issues, and the PDF status cell uses only DP. |
| 9 | Propagation can generate extra or broad tasks | [VERIFIED: C01] Unknown IDs are silently dropped, no-provider fallback affects all systems, purposes are truncated, tasks commit separately, and urgency deadlines are app policy. [RECORDED: docs/qa_propagation_eval.md] A synthetic run invented an extra test-verification action. No real-law validation or startup watcher exists. |
| 10 | Packaging/version and corpus maintenance gaps | [VERIFIED: C01/C02] Unused declared packages, an old `.bak` registrar, unpinned CPU torch/base image/Prometheus tag and copied-vs-image source increase drift risk. Only EU has a corpus. [RECORDED: docs/real_weasyprint_report.md] One build exceeded the deadline and failed to produce an image. [UNVERIFIED] Current image equivalence, legal updates, backups and deployment recovery are not established. |

### What the failures actually said

[VERIFIED: C04] The full wrong-tier reasoning is preserved in the case tables/failure quotations above. The elderly targeting model said “it defaults to MINIMAL_RISK” after excluding vulnerability exploitation; the fresh crime profiler instead selected Annex III point 6(d). [RECORDED: docs/heldout_preflight_report.md; docs/heldout_article5_pins.json] Earlier selection omitted the vulnerable-age clause. [VERIFIED: C04, fresh_context_preflight.json] Fresh had the full screen, so its remaining false negative cannot be explained merely by a missing Article 5 chunk. No new tuning or rerun was performed to repair that result.

[VERIFIED: C04] Saved confidence values are self-reported model outputs, not calibrated probabilities. No Brier score, reliability diagram or probabilistic correctness calibration is recorded. The 0.7 review cutoff is a policy check, not a statistical boundary. The original labelled review count is zero of 15 despite provision misses. Held-out originally flags ten of ten due to exclusions; offline scoping drops this to three of ten without changing outputs. Fresh flags one of seven (schema repair), and misses the wrong-tier case.

[VERIFIED: C01] Review reasons cover fallback, schema repair, dropped citations, confidence below 0.7, missing chunks, prohibited-screen incompleteness, supporting identity incompleteness and tier/citation inconsistency. MINIMAL_RISK with support is flagged; LIMITED_RISK needs Article 50; HIGH_RISK needs Annex III or Article 6(1); PROHIBITED needs Article 5 with paragraph/point. These rules cannot catch a coherent but wrong HIGH_RISK answer supported by an available annex, or an omission in a regulation summary. “needs_review=false” means no implemented check fired, not human/legal approval.

[VERIFIED: C01/C02] Stale/dead items include `core/agents/registrar.py.bak`, RBI classifier/fallback prompts blocked by the corpus gate, old Claude-only class descriptions, unused QueryTypeOutput after deterministic routing, and unused packages listed in the dependency table. YAML policy suggests scheduling, retention, calibration and additional frameworks that active code does not implement. A TODO/FIXME search of Python/TS/TSX source found no literal markers; absence of those markers does not mean the roadmap is finished.

[VERIFIED: C01] Hardcoded values include embedding model/collection naming, framework map, review-confidence cutoff, fallback keyword tiers/confidences, propagation due-day policy, compliance score penalties, dashboard actor labels, API/presentation version labels and PDF thresholds/credit-specific wording. The fallback does not model every prohibited use; it uses broad keyword rules and flags fallback. Existing cache files persist generated classification data and are not encrypted by this application.

[VERIFIED: C01] Shared LLM caching redacts configured key values and stores hashes rather than raw prompts as filenames; usage rows store provider/model/status/token metadata, not prompt text. `.gitignore` and `.dockerignore` exclude dotenv/cache/usage files. This helps secrets handling but does not prove no historical leak in all Git objects, backups or external logs. No secret-value scan of `.env` or full historical payloads was performed; this task never opened that file.

[VERIFIED: C01] Current database predicates use SQLAlchemy expressions/bound values; the advisory lock and corpus queries bind identities/names instead of interpolating raw user strings. That is evidence of parameterized paths, not a full SQL-injection audit. Duplicate protection is exact/case-sensitive active name/version policy and does not catch semantic duplicates or versions created before the policy; arbitrary alternative names/versions are still allowed.

[VERIFIED: C01/C08] There is no indexed RBI text, so RBI is not assessed. DPDP/EBA names appear in update schema/YAML, not classification corpus implementations. [UNVERIFIED] Full regulatory coverage, authoritative interpretation, applicability dates and ongoing amendments are not established by the EU PDF alone.

### Five README-versus-evidence discrepancies to remember

1. [VERIFIED: C04/C12; ../README.md] Labelled 11/15 is described as supporting-citation matches, but the normalization searches checked exclusions too.
2. [VERIFIED: C04/C12; ../README.md] Fresh is summarized as 6/7 canonical/supporting matches; the saved all-role canonical metric is 7/7. Supporting-only recomputation is 6/7, so the missing scoring-definition distinction matters.
3. [VERIFIED: C01/C08; ../README.md] Drift dilution is described as across 20 features; the stored map and mean use 21, including Amount.
4. [VERIFIED: C01/C02; ../README.md] PSI info 0.10 is listed with alert thresholds, but the active monitor checks only warning/critical; no INFO alert path implements that setting.
5. [CLAIMED: ../README.md] The current credit dossier is five pages. [VERIFIED: C09] The available independently checkable real PDF is ten pages. [UNVERIFIED] The later layout claim is not a fresh saved HTTP/PDF measurement; these are different versions, not proof that the current renderer necessarily still emits ten pages.

[VERIFIED: C01/C04] Additional disagreements are historical: AGENTS.md still describes four tests/277 chunks/PGVector failure, whereas today's tests and database are 118/574; the early request said all metadata was General, but the saved diagnosis records 144/277. Keep chronology rather than rewriting either source.

## 8. Challenges faced and how they were solved

[VERIFIED: C10] The full all-branch commit history was read, including the initial May/June commits, not just recent fixes. Specific root causes below rely on diffs and historical reports, not on subjects alone. The lesson column is an engineering interpretation of that evidence, not a new experiment.

| Period / evidence | Symptom and root cause | Fix / what the evidence establishes | Lesson |
|---|---|---|---|
| May–June initial commits and merge | [VERIFIED: C10] Initial uploads, folder deletion/replacement and merge show repository assembly. [UNVERIFIED] No saved root-cause/performance evidence establishes why each restructuring occurred. | Commit subjects/full chronology in Appendix. | Do not invent architectural intent from upload history. |
| 2026-10-01, 20fa0fd | [VERIFIED: C10/C01] Alert GET/PSI smoothing/tests/Vite env fixes are recorded in the commit. [RECORDED: README history and demo fixes] Zero bins produced unstable PSI behavior. | Current proportions are clipped and renormalized; array/batch tests exercise identical and shifted data. | Zero-proportion numerical handling must be explicit. |
| 2026-10-01, 2264d04 | [VERIFIED: C10] Reference histogram edges failed to include out-of-range current values. | Diff adds negative/positive infinite edge buckets and skips insufficient unique bins. Infinite **edges** retain observations; smoothing prevents infinite PSI **scores**. | A distribution-shift metric must count the very values that drift beyond training support. |
| 2026-10-01/02, 70f15fa, 0e9432e | [RECORDED: ../README.md; docs/dashboard_readiness_20261006.md] Natural synthetic gaps/shifts were too weak to reliably produce advertised alerts. | [VERIFIED: C01/C02] Credit `--inject-bias` flips an opt-in fraction (default 0.35) of under-30 good labels; fraud `--drift` adds/subtracts a configurable shift to V1/V3/V14. Runners submit batches over HTTP. | Disclose intentional stress injection and separate it from real-world prevalence. |
| 2026-10-02, 3cfce94 | [VERIFIED: C10] Debian package spelling used libgdk-pixbuf2.0-0. | Dockerfile diff changes it to libgdk-pixbuf-2.0-0. | Platform package names are deployment dependencies, not Python code bugs. |
| 2026-10-03, 1578f92 | [RECORDED: docs/rag_retrieval_report.md] Long/dependency-heavy builds and CPU requirement; [UNVERIFIED] Exact CUDA download gigabytes/retry duration are not present in a retained build log. | [VERIFIED: C10] Dockerfile preinstalls torch from CPU index. [RECORDED: same report] Successful final rebuild inspected CPU torch/no NVIDIA. | Pin/verify installation source; do not claim a precisely measured bandwidth saving without logs. |
| 2026-10-03, 1578f92 | [RECORDED: AGENTS.md; docs/rag_retrieval_report.md] PGVector rejected connection_string; package was langchain_postgres. | [VERIFIED: C01] connection/embeddings constructor arguments, from_documents embedding, psycopg URL and dependency; collection reset for replacement ingestion. | Read the installed integration's API and distinguish constructors from factory signatures. |
| 2026-10-03, 1578f92 | [RECORDED: docs/rag_retrieval_report.md] 177/277 oversized chunks, split-word pypdf text, 144 General tags, credit text outside embedded prefix. | PyMuPDF, exact headings/state, paragraph/annex-aware token-sized chunks and heading prefixes; historical unfiltered 4/6 → 6/6. | Measure embedding truncation and provenance before tuning scoring. |
| 2026-10-03, 1578f92 | [RECORDED: docs/rag_retrieval_report.md] Default pytest: three pass plus fixture-source error; plain assertions passed. Host assertion-rewrite bytecode retained a Windows filename unavailable in Linux. | Removed container test bytecode; `.dockerignore` excludes caches/pyc. Unchanged default pytest then passed four tests in a fresh image. | Copy source, not host interpreter/test caches. |
| 2026-10-05, 5376b7d, 32dd82c | [RECORDED: commits and saved live fixtures] Provider switch/model-display-name error. | [VERIFIED: C01] Settings rejects spaces, uppercase, quotes and models/ prefix with “use the API model ID, not the display name”; model comes from env. Shared official SDK/caps/cache/schema layer added. | Validate configuration before spending quota; provenance follows the actual provider. |
| 2026-10-05, a44a9b5 | [RECORDED: llm_*_v2.json and commit] Recitals crowded context; annex title referencing Article 6 misled grounding; RBI was generated without indexed text. | Non-recital classification, pins, own-identity grounding, no-corpus status and per-framework review. | Match source identity separately from cross-references in titles. |
| 2026-10-05, 69d58c6, 1d1856a | [RECORDED: labelled_eval_report.md] Correct tiers coexisted with wrong/missing provision fields; raw strings differed from separate structured fields. | Strict primary score plus documented post-run normalization; canonical strings retain raw identity; excluded checks separated; tier consistency flags. | Never silently change a scoring rule after observing outputs. |
| 2026-10-05, b72920e, d1c483e | [RECORDED: heldout_eval_report.md; prohibition_screen_report.md] Elderly exploitation was minimal; one Article 5 chunk omitted (b), and inferred fields changed which chunk was selected. Review flagged exclusions on all ten cases. | Full five-chunk prohibition screen, description-only query, coverage guard; supporting-only completeness; explicit output schema. Offline review 10/10 → 3/10, canonical unchanged 6/10; not a new measurement. | Presence/format guards can reduce mechanical failures but cannot establish reasoning correctness. |
| 2026-10-06, 9f98010 | [VERIFIED: C04] Fresh 6/7 tier agreement; future-crime false negative persisted despite full screen. | Frozen outputs retained; no result-driven tuning. | More context does not eliminate model precedence mistakes. |
| 2026-10-06, bdb74f6 | [RECORDED: real_weasyprint_report.md] Local weasyprint.py (0.0.0-shim) shadowed site-packages; real render then failed with AttributeError: 'super' object has no attribute 'transform' on pydyf 0.12.1. | Removed shim/reportlab dependency; real WeasyPrint 62.3 with pydyf 0.10.0; import-location/version regression. Existing system libraries sufficed. | Import success alone does not prove the intended renderer or compatible backend API. |
| Same rebuild episode | [RECORDED: real_weasyprint_report.md] Windows cp1252 progress decoding failed; Docker continued. First cancellation removed a history record rather than the child process. Build stopped only at roughly 22 minutes, exceeding the 15-minute rule. | Explicit child-process termination verified; no successful image produced in that episode. Container corrected manually. [UNVERIFIED] Later image persistence was not established by that report. | Watch child processes and verify cancellation; do not describe a failed bounded build as success. |
| 2026-10-06, 759e2e2, e57bf14 | [VERIFIED: C10/C01] Dashboard raw citations/ID input and thin alerts; PDF provenance/hash labels/layout weaknesses. | Readable framework cards, system dropdown/download/resolve, sanitized RBI wording, fairness groups; PDF provider/reasoning/alerts and word-bound excerpts/tighter layout. | Expose limitations and evidence instead of polishing unsupported compliance claims. |
| 2026-10-06 → 2026-10-10, 7d44462, 7bdd33c | [RECORDED: qa_propagation_eval.md] Q&A lost names, status and reasoning; two LLM calls/question; regulation cache missing. | SQL-backed facts/row sources, one-call why/regulation, fixed decline, article filter before top-k and named HuggingFace cache. | Use the database for exact facts and constrain generation to explanation with evidence. |
| 2026-10-10, 9676af0 | [VERIFIED: C10] README honesty pass names actual scores/limitations. | Current documentation distinguishes prototype, RBI absence, no auth and omissions. Remaining definition/count discrepancies are listed above. | Keep headline metrics aligned with their raw definitions and versions. |

## 9. What is planned or missing

[CLAIMED: ../README.md] The roadmap presents registry, EU RAG/classification, monitoring, audit and dashboard as completed prototype capabilities; propagation, Q&A, Anthropic live support and operational metrics as partial; RBI, DPDP/EBA, OAuth/RBAC, local LLM, dashboard Q&A and larger independent evaluation as future work. [VERIFIED: C01–C03] Their current boundaries are the source behaviors described above, not production acceptance criteria.

[VERIFIED: C01–C03] Missing implementation/evidence includes authoritative additional corpora, automatic regulatory acquisition/monitoring, watcher lifecycle wiring, scheduled prediction evaluation, notifications, retention enforcement, real model-card measurements, provider-output calibration, robust entity/intent routing, an explicit manual approval workflow, per-clause semantic grounding, PDF status alignment with configurable policy, source escaping/resource controls, durable failure behavior, installed SQLite driver declaration, migration workflow, consistent cache/image versioning and complete dashboard governance operations.

[UNVERIFIED] There is no evidence here of production customer adoption, real-bank deployment, throughput/load benchmarks, cloud scaling, disaster recovery, security assessment, legal expert validation, model fine-tuning benefits, autonomous compliance certification, regulator acceptance or universal multi-framework coverage. The present report deliberately does not fill those gaps with hypothetical design claims.

## 10. Interview preparation

### 60-second pitch

[VERIFIED: C01–C04/C07–C09; source and recomputation, not new LLM runs] “I built ARGUS as an AI governance prototype connecting registration, regulatory classification, batch monitoring and audit evidence. It has a FastAPI backend, Postgres/pgvector and a React dashboard. The current database has 574 EU AI Act chunks with provision and page metadata. Registration uses a shared provider interface with validation, caching and call limits; factual registry Q&A uses database rows rather than an LLM. I fixed retrieval truncation and added a full prohibition-context check, but I do not claim legal automation. Recomputing the saved sets gives 15 of 15, nine of ten and six of seven correct tiers, with serious false negatives. Today the container passed 118 mocked/local tests. The project taught me to separate provenance, grounding and formatting checks from actual correctness, and to report failures honestly.”

### Three-minute walkthrough

[VERIFIED: C01–C04/C07–C09] “A registration enters a typed FastAPI route. Before generation, a service checks active name/version duplicates. A Registrar enriches missing metadata and creates a card through the shared LLM service. The classifier selects the submitted description as its retrieval query. It checks which framework has an indexed corpus, includes all Article 5 paragraph-1 chunks, Article 6, Article 50, the nearest Annex III sub-chunk and an additional non-recital result, then validates prohibition-screen coverage before requesting a tier.

“The shared service handles provider/model identity, strict JSON schemas, prompt-hash cache, per-process caps and throttling. Generated citation identities are checked against supplied chunk metadata; supporting citations get canonical display fields and completeness checks. Exclusions are shown separately. The highest assessed framework tier is stored with reasoning and provenance. Those safeguards reduce mechanical mistakes, but they are not semantic legal verification.

“Monitoring is another path: callers submit labels, predictions, protected groups and reference/current features. Fairlearn computes demographic parity and equalized odds; PSI uses reference quantiles with infinite edge buckets, smoothed proportions and per-feature alerts. Snapshots and alerts are linked to the system UUID. The React pages show those records and resolve alerts. An audit route renders the collected state through Jinja and real WeasyPrint and stores the PDF's SHA-256 separately from the source-HTML hash.

“Q&A facts come from selected registry/alert rows with explicit sources. Why/regulation questions allow one shared generation attempt, and out-of-scope questions decline without generation. My tests passed in the existing container, but most provider behavior is mocked. Saved evaluation still shows a prohibited case classified minimal and another classified high-risk. One reason was missing context; the later remaining miss shows that adding all context is insufficient. Citation identity agreement can even look perfect while the model excludes the correct prohibition. I would prioritize authentication, reliable persistence/error signaling, semantic evaluation and larger independent labels before deployment.”

### Fifteen likely technical questions

1. **Why RAG instead of fine-tuning?** [VERIFIED: C01] The implementation retrieves auditable source text and metadata at inference time; no regulatory fine-tuning exists. [RECORDED: rag_retrieval_report.md] The work addressed missing/truncated provisions. [UNVERIFIED] I cannot claim an experimentally demonstrated advantage over fine-tuning.
2. **Why did the original embedding search fail?** [RECORDED: rag_retrieval_report.md] The model truncated at 256 tokens, 177 of 277 chunks exceeded that, and credit scoring lay after the embedded prefix. Extraction noise and weak heading metadata compounded it.
3. **How do you chunk?** [VERIFIED: C01] Structure-aware article/annex splitting, heading prefix per subchunk, token budget including special tokens, overlap and page metadata; Annex III is split by area/subpoint.
4. **Why pin provisions?** [VERIFIED: C01/C04] A single nearest prohibition chunk missed a known clause. The full screen prevents omission, while anchor provisions are explicitly retained. It biases availability metrics and still cannot force correct reasoning.
5. **Is retrieval deterministic?** [VERIFIED: C01] It now uses submitted purpose only, so Registrar inference no longer changes the query. [UNVERIFIED] Repeated contexts across corpus/model/database/tie-breaking changes are not guaranteed.
6. **What does grounding verify?** [VERIFIED: C01] The citation's own article/annex/point identity exists in supplied metadata. It does not prove paragraph text, excerpt accuracy, scope or legal applicability. Titles containing cross-references do not become citation identities.
7. **Why strict and canonical citation scores?** [VERIFIED: C04/C12] Exact strings fail when fields are split; canonical strings join explicit fields. Labelled normalization inferred paragraph 1 after the run, whereas current output does not. Exclusion-role counting must be stated.
8. **How was evaluation designed?** [VERIFIED: C04] Owner labels, fixed purpose descriptions, one saved response per case and confusion matrices; separate clear/ambiguous groups. Retrieval changed between sets, and labelled normalization was post-run. It is exploratory evidence, not an independent benchmark.
9. **What is PSI?** [VERIFIED: C01] A sum of proportion differences times log-ratios over common bins. Reference-derived quantiles, infinite edge buckets, smoothing and per-feature alerts handle the implemented distribution comparison. Mean PSI can hide a drifting feature.
10. **What is demographic parity here?** [VERIFIED: C01] The spread in group positive-prediction rates via Fairlearn. It is not proof of discrimination, and base-rate/context differences require interpretation.
11. **What does equalized odds add?** [VERIFIED: C01] Fairlearn compares outcome-conditioned rates across groups. It uses actual labels as well as predictions, unlike parity's positive-rate comparison. The batch must have trustworthy labels and enough subgroup examples.
12. **How do EU tiers map?** [VERIFIED: C01] The classifier output enum is PROHIBITED, HIGH_RISK, LIMITED_RISK, MINIMAL_RISK or UNCLASSIFIED; the prompt screens prohibition, high-risk and transparency conditions. [UNVERIFIED] These prototype labels are not a complete authoritative statement of current law.
13. **Why use SQL for Q&A?** [VERIFIED: C01] Exact lists/counts/owners/tiers/alerts already exist in rows. Selection plus deterministic formatting avoids generated counts; explanations retain at most one generation. Keyword routing remains limited.
14. **What does needs_review mean?** [VERIFIED: C01/C04] An implemented mechanical reason fired, such as fallback, repair, drop, low confidence or inconsistent/incomplete support. It is not a detector of every wrong answer or calibrated uncertainty.
15. **How do you protect quota?** [VERIFIED: C01] Shared process budget, spacing, hash cache, bounded SDK/service retries and logged usage. Caps reset with process restarts and are not a distributed/daily account budget; Q&A intentionally makes no retry.

### Five hard questions

1. **Would you deploy it to make loan decisions?** [VERIFIED: C04/C01] No: there are false negatives, anonymous admin access and transient DB fallback. It is governance assistance, not a decision or compliance authority.
2. **Why did 100% citation matching coexist with a prohibited miss?** [VERIFIED: C04/C12] Fresh all-role matching accepted the expected prohibition in exclusions; supporting-only is six of seven. Identity matching cannot validate the assigned tier or prohibition precedence.
3. **Did adding all Article 5 text solve the problem?** [VERIFIED: C04] Fresh still misclassified future-crime profiling with complete screen coverage. I can show the recorded reasoning and report the miss; I cannot claim the elderly case was fixed without a new independent measurement.
4. **Is confidence 0.95 trustworthy?** [VERIFIED: C04] A wrong-tier fresh case has that value. It is self-reported, uncalibrated and insufficient for approval. The review cutoff does not make it probabilistic evidence.
5. **Do passing tests and a hashed PDF establish compliance?** [VERIFIED: C07/C09] Tests validate code paths/contracts and the hash validates byte integrity. Neither validates regulatory interpretation, completed controls or regulator acceptance. Local tests, historical model measurements and deployment checks are different evidence.

### Claims not to make

[UNVERIFIED] Do not claim production readiness, complete authentication/RBAC, automatic legal compliance, all-framework assessment, legally calibrated confidence, a fine-tuning comparison, autonomous update ingestion, comprehensive hallucination prevention, statistically established model accuracy, browser E2E verification, current PDF latency/page count, a successful rebuild for every historical change, distributed daily quota enforcement, real Anthropic validation, or zero sensitive-data exposure. [VERIFIED: C04/C01] Do not call checked exclusions supporting citations, conceal the false negatives, combine changing versions into a headline universal accuracy, or call LangGraph an active orchestration dependency.

## 11. Appendix

### Abridged file tree

[VERIFIED: C02] Abridged current layout, excluding secrets, installed dependencies and generated caches:

```text
../AGENTS.md
../README.md
argus/
  api/main.py, deps.py, routers/{registry,monitoring,audit,qa}.py
  config.py
  core/{llm,llm_schemas,citations,schemas,regulatory_references}.py
  core/agents/{registrar,risk_classifier,drift_monitor,audit_generator,reg_propagation}.py
  core/agents/registrar.py.bak
  core/registry/{models,service}.py
  db/{database.py,init.sql}
  rag/{ingestion,retriever,prohibition_screen}.py
dashboard/{package.json,package-lock.json,Dockerfile,vite.config.ts,src/}
demo_models/{credit_scoring,fraud_detection,doc_classifier}/train.py
scripts/                 evaluation, preflight, rescoring and demo runners
tests/test_*.py, conftest.py, fixtures/
docs/                    recorded reports/PDF evidence and audit_pages/
policies/default_policy.yaml
regulations/             corpus inputs (PDFs ignored)
Dockerfile.backend, docker-compose.yml, requirements.txt
.gitignore, .dockerignore
```

### Commands and verification boundaries

[VERIFIED] Commands were run from the repository root unless a nested-directory context is stated. Reads/searches were batched in PowerShell; no build, startup, ingestion, registration, live Q&A or generation was performed. Python snippets were passed on stdin, not saved as helper files. Some large outputs required narrower follow-up reads; a wrong first models path was corrected to `argus/argus/core/registry/models.py`. UTF-8 was explicitly used after a local cp1252 decoding failure.

| ID | Command / operation actually performed | What it establishes |
|---|---|---|
| C01 | `Get-Content AGENTS.md`; Get-Content attached Pasted text.txt; Get-Content selected source/config/docs with `-Encoding UTF8` | task rules, control flow and saved documentary statements; actual dotenv contents never read |
| C02 | `rg --files argus/argus`; `rg -n` for imports, endpoints, dashboard calls, thresholds, TODO/FIXME and injection flags | source presence/search results; not runtime reachability proof |
| C03 | Python stdin: `ast.parse` over project `.py`; collect imports, class mapped columns and decorated routes; read requirements/package JSON and env-example assignment names | dependency/table/API declarations and import evidence; no provider initialization |
| C04 | Python stdin: JSON load three frozen result sets; count `expected_tier == predicted_tier`, difficulty groups and `Counter((expected_tier,predicted_tier))`; read retrieval/preflight/usage objects | recomputed frozen counts and evidence disagreements |
| C05 | Python stdin: whitelist status/timestamp/cache/token fields from logs/llm_usage.jsonl; Counter/status and numeric sums | local historical usage snapshot; no raw log dump or prompts |
| C06 | nested: `docker compose ps --format json` | existing running services only; initial sandbox socket access was denied, read-only approved retry succeeded |
| C07 | nested: `docker compose exec -T backend pytest -q` | 118 passed, four warnings, 15.29 seconds; temporary test process completed |
| C08 | nested: `docker compose exec -T db psql -U argus -d argus -c "SELECT ..."`, read-only statements listed below | DB engine, vectors, collections, active systems, monitoring state and tables |
| C09 | Python stdin: `hashlib.sha256(Path(...).read_bytes())`; `len(pypdf.PdfReader(...).pages)`; file stat | saved real PDF hash, bytes and page count, not current HTTP generation |
| C10 | `git log --all --date=short --format='%h %ad %s'`; scoped `git show` for Dockerfile/PSI fixes; `git status --short` | full commit chronology, selected verified diffs, worktree scope |
| C11 | Python stdin credential-pattern and section-count check of this new report, then `git status --short` | no requested key-like patterns, eleven main sections and only the new file changed |
| C12 | `runpy.run_path` on pure `scripts/analyse_labelled_provisions.py` and `argus/core/citations.py`, with non-main run names; apply scoring functions to JSON | recomputed original normalization and later canonical identities without running their mutation/measurement mains |

[VERIFIED: C08] The executed read-only SQL statements included:

```sql
SELECT table_name,string_agg(column_name, ', ' ORDER BY ordinal_position) AS columns
FROM information_schema.columns WHERE table_schema='public'
GROUP BY table_name ORDER BY table_name;
SELECT current_database(), version();
SELECT count(*) AS vector_chunks,
       min(vector_dims(embedding)) AS min_dimension,
       max(vector_dims(embedding)) AS max_dimension
FROM langchain_pg_embedding;
SELECT c.name, count(*) FROM langchain_pg_embedding e
JOIN langchain_pg_collection c ON e.collection_id=c.uuid GROUP BY c.name;
SELECT system_id,name,version,risk_tier FROM ai_systems WHERE is_active=true;
SELECT table_name FROM information_schema.tables
WHERE table_schema='public' ORDER BY table_name;
SELECT cmetadata->>'section_type',count(*) FROM langchain_pg_embedding GROUP BY 1;
SELECT count(DISTINCT cmetadata->>'article_number'),
       count(DISTINCT cmetadata->>'annex_id') FROM langchain_pg_embedding;
SELECT s.system_id, count(DISTINCT a.id) FILTER (WHERE NOT a.resolved),
       count(DISTINCT f.id)
FROM ai_systems s LEFT JOIN governance_alerts a ON a.system_id=s.id
LEFT JOIN fairness_snapshots f ON f.system_id=s.id
WHERE s.is_active GROUP BY s.system_id;
SELECT s.system_id,f.sample_size,f.demographic_parity_diff,
       f.equalized_odds_diff,f.psi_score,f.metrics_detail
FROM fairness_snapshots f JOIN ai_systems s ON f.system_id=s.id WHERE s.is_active;
```

[VERIFIED: C04/C12] This read-only Python reproduces the central counts. Run from nested project root with `python -` (PowerShell here-string on stdin); it does not alter the fixtures or call a provider:

```python
import collections, json, pathlib, runpy
p = pathlib.Path('.')
analysis = runpy.run_path(str(p/'scripts/analyse_labelled_provisions.py'),
                         run_name='readonly_analysis')
canonical = runpy.run_path(str(p/'argus/core/citations.py'),
                          run_name='readonly_citations')['canonicalize_citation']
for name in ('labelled', 'heldout', 'fresh'):
    report = json.loads((p/f'tests/fixtures/{name}_results.json').read_text(encoding='utf-8'))
    rows = report['results']
    print(name, len(rows), sum(r['expected_tier'] == r['predicted_tier'] for r in rows))
    print(collections.Counter((r['expected_tier'], r['predicted_tier']) for r in rows))
    for difficulty in ('clear', 'ambiguous'):
        group = [r for r in rows if r['difficulty'] == difficulty]
        print(difficulty, len(group), sum(r['expected_tier'] == r['predicted_tier'] for r in group))
    if name == 'labelled':
        a = analysis['analyse'](report)
        print('strict/normalized', a['strict_matches'], a['normalized_matches'])
    else:
        for include_exclusions in (False, True):
            count = 0
            for r in rows:
                f = r['response']['regulatory_citations']['EU_AI_ACT']
                support = f['citations']
                candidates = support + (f.get('exclusions_checked', []) if include_exclusions else [])
                expected = r['expected_provision']
                count += (not support if expected == 'none' else any(
                    not canonical(c)['citation_incomplete'] and
                    canonical(c)['canonical_citation'] == canonical({'article': expected})['canonical_citation']
                    for c in candidates))
            print('canonical, include exclusions:', include_exclusions, count)
```

[UNVERIFIED: not run now] Historical retrieval can be reproduced with `python scripts/eval_retrieval.py --help` followed by its chosen framework/index settings, but today's code cannot recreate an older index/version automatically. Ingestion is `python -m argus.rag.ingestion --help` and its framework/PDF inputs; it replaces data and was not run. Demo commands are `python scripts/run_bias_demo.py --help` and `python scripts/run_drift_demo.py --help`; they create monitoring rows and were not run. `python scripts/run_labelled_eval.py --help` shows `--set`, `--results`, `--report`, `--call-cap` and `--base-url`; **running it registers systems and can call the hosted provider**. Never rerun a frozen measurement into its original result/report paths. Propagation uses `RegPropagationAgent.process_file`; it creates tasks/alerts and renames a file. Audit generation is POST `/api/v1/audit/generate-dossier`, then GET `/api/v1/audit/records/{id}/download`; it creates an audit record/file. These are reproducibility entry points, not commands executed in this documentation task.

[UNVERIFIED: not run now] Frontend verification is `npm run build` from `dashboard/`. Image installation would require a deliberate backend/dashboard rebuild followed by recreation; no rebuild is needed to create this report. Recreating a copied-code container can lose fixes not baked into its image. No Docker shutdown was performed: pre-existing services were left in their original running state and no new long-lived process was created.

### Explicit reproduction recipes (not executed in this task)

[UNVERIFIED: future execution] From the nested project, the following commands reproduce the **current** six-query retrieval and local regression checks, not the original index/old version. They use the existing backend environment and do not require a hosted LLM call:

```powershell
docker compose exec -T backend pytest -q
docker compose exec -T backend python scripts/eval_retrieval.py
docker compose exec -T backend python scripts/eval_retrieval.py --classification
```

[UNVERIFIED: future execution] For a new measurement, the runner's real flags are below. The reproduction_* destinations are **proposed new paths, not evidence files**; first ensure they do not exist. These commands would register/delete eval systems and can make real provider calls. The normal estimates are 30, 20 and 14 calls; repair/retries can increase them. A fresh, appropriately budgeted backend process and account allowance are prerequisites. They do not reproduce a previous model output deterministically; exact historical comparison requires the corresponding old code/corpus/settings. Never execute them into an earlier results/report path, and do not change frozen labels.

```powershell
python scripts/run_labelled_eval.py --set tests/fixtures/labelled_set.json --results tests/fixtures/reproduction_labelled_results.json --report docs/reproduction_labelled_report.md --call-cap 34
python scripts/run_labelled_eval.py --set tests/fixtures/heldout_set.json --results tests/fixtures/reproduction_heldout_results.json --report docs/reproduction_heldout_report.md --call-cap 24
python scripts/run_labelled_eval.py --set tests/fixtures/fresh_set.json --results tests/fixtures/reproduction_fresh_results.json --report docs/reproduction_fresh_report.md --call-cap 20
```

[UNVERIFIED: future execution] Recompute strict/normalized labelled scores by loading its frozen JSON and calling `analyse` via non-main `runpy`, as in the read-only script above. Do not execute `analyse_labelled_provisions.py` directly: its main rewrites the historical report. The same rule applies to offline rescoring: inspect `scripts/rescore_heldout_offline.py`, use its pure calculation path, and compare with `tests/fixtures/offline_heldout_rescoring.json`; do not overwrite the saved offline report. Saved per-call fresh SDK token counts are already available in `usage_records` and need no new call to sum.

[UNVERIFIED: future execution] To reproduce audit byte checks on the **saved** PDF, run this read-only Python from the nested folder:

```python
import hashlib, pathlib
from pypdf import PdfReader
pdf = pathlib.Path('docs/credit_audit_real_weasyprint.pdf')
print(pdf.stat().st_size, len(PdfReader(pdf).pages))
print(hashlib.sha256(pdf.read_bytes()).hexdigest())
```

[UNVERIFIED: future execution] If Poppler is installed, `pdffonts docs/credit_audit_real_weasyprint.pdf` lists its fonts, and `pdftoppm -r 80 -png docs/credit_audit_real_weasyprint.pdf NEW_OUTPUT_PREFIX` creates new rasters; use a new destination rather than overwriting `audit_pages`. For a fresh HTTP PDF, send a JSON `system_id`/`requested_by` body to POST `/api/v1/audit/generate-dossier`, use returned `id` at the download route, time the POST, and compare downloaded SHA-256 to returned `content_hash`. That is a new audit record/file, not reproduction of byte-identical historical output.

[UNVERIFIED: future execution] Demo reproduction requires the trainer artifacts and the exact recorded injection flags, then `run_bias_demo.py` / `run_drift_demo.py` with their `--system-id` and `--api-url` options. Their `--help` commands reveal optional artifact paths. Trainers write models/CSVs and runners create snapshots/alerts; do not rerun against kept demo rows to pretend the original state was unchanged. Q&A fixtures are `tests/fixtures/qa_questions.json`; POST each saved question once to `/api/v1/qa/ask`, recompute registry ground truth first and retain actual retrieved text for regulation comparisons. Propagation's recorded synthetic text and task/cleanup procedure are in `docs/qa_propagation_eval.md`; invoke `process_file` once and validate/delete only that run's rows. Both generation paths can use the provider, so quotas and stop conditions must be established before any such future run.

### Full commit chronology

[VERIFIED: C10] Full abbreviated commit/date/subject history, newest first:

```text
9676af0 2026-10-10 README: real evaluation numbers, limitations, Gemini quickstart
7bdd33c 2026-10-10 Q&A: deterministic SQL for registry facts, scoped LLM paths, HF cache volume
7d44462 2026-10-06 Propagation and Q&A live evaluation: propagation passes, Q&A partial
e57bf14 2026-10-06 Audit dossier: LLM provenance, alert detail, tighter layout
759e2e2 2026-10-06 Dashboard: alert detail and resolve, audit dropdown and download, system detail cards; RBI references marked unverified
bdb74f6 2026-10-06 Remove WeasyPrint shim, pin pydyf, verify audit PDF with real WeasyPrint
9f98010 2026-10-06 Fresh evaluation: 6/7 tier accuracy after Article 5 screen fix
681d85a 2026-10-05 Lock fresh evaluation labels before running
d1c483e 2026-10-05 Pin full Article 5(1) screen, deterministic retrieval, scope completeness flags to supporting citations
b72920e 2026-10-05 Held-out evaluation: 9/10 tier accuracy; baseline results before Article 5 fix
1948c11 2026-10-05 Lock held-out labels before evaluation
1d1856a 2026-10-05 Pinned Article 5/6/50 retrieval, canonical citations, tier-consistency checks
69d58c6 2026-10-05 Labelled eval: 15 cases, strict and normalized provision analysis, duplicate registration policy
a44a9b5 2026-10-05 Classification retrieval without recitals, per-framework status, grounded v2 fixtures
32dd82c 2026-10-05 Live Gemini run: model ID validation, fixtures
5376b7d 2026-10-05 Add provider-agnostic LLM layer: Gemini/Anthropic, caching, caps, grounding check
1578f92 2026-10-03 Structure-aware RAG chunking with PyMuPDF, retrieval eval, CPU torch Dockerfile
9f422ee 2026-10-03 Add AGENTS.md agent rules
3cfce94 2026-10-02 Dashboard fixes, Dockerfile package fix
0e9432e 2026-10-02 Reproducible drift demo, README honesty pass
70f15fa 2026-10-01 Add opt-in bias injection, bias and drift demo runners
2264d04 2026-10-01 Fix PSI binning to use reference edges, add bias demo runner
3f6f874 2026-10-01 Remove temporary debug scripts
20fa0fd 2026-10-01 Fix alert GET, PSI smoothing, add tests, fix Vite env, move live script
50fee2e 2026-06-02 Merge branch 'main' of https://github.com/Akshatha-Gadasandula/ARGUS-AI-Governance-Risk-Unified-System
fe78b02 2026-06-02 updated folder
bd3b703 2026-06-02 Delete argus directory
d5080e6 2026-05-23 Add files via upload
fccbf80 2026-05-23 Update README.md
c176513 2026-05-23 Initial commit
```

### Evidence inventory

[VERIFIED: C02/C03] The following paths exist in the repository at report preparation. A file's existence is not independent verification of its claims. Source paths cited in earlier sections supplement this artifact inventory; ignored runtime logs/cache and the current Postgres state are explicitly separate from tracked evidence. The attachment containing the task is outside the repository and contains instructions, not experimental results.

- `docs/audit_pages/page-01.png`
- `docs/audit_pages/page-02.png`
- `docs/audit_pages/page-03.png`
- `docs/audit_pages/page-04.png`
- `docs/audit_pages/page-05.png`
- `docs/audit_pages/page-06.png`
- `docs/audit_pages/page-07.png`
- `docs/audit_pages/page-08.png`
- `docs/audit_pages/page-09.png`
- `docs/audit_pages/page-10.png`
- `docs/citation_retrieval_report.md`
- `docs/classification_context_after.txt`
- `docs/classification_context_before.txt`
- `docs/credit_audit_real_weasyprint.pdf`
- `docs/dashboard_http_checks_20261006.json`
- `docs/dashboard_readiness_20261006.md`
- `docs/dashboard_seed_20261006.json`
- `docs/fresh_context_preflight.json`
- `docs/fresh_eval_report.md`
- `docs/heldout_article5_pins.json`
- `docs/heldout_eval_report.md`
- `docs/heldout_preflight_report.md`
- `docs/heldout_retrieval_after.json`
- `docs/heldout_retrieval_before.json`
- `docs/labelled_eval_report.md`
- `docs/offline_heldout_rescoring.md`
- `docs/prohibition_context_tokens_after.json`
- `docs/prohibition_context_tokens_before.json`
- `docs/prohibition_retrieval_after.json`
- `docs/prohibition_retrieval_before.json`
- `docs/prohibition_screen_report.md`
- `docs/prometheus.yml`
- `docs/qa_propagation_eval.md`
- `docs/rag_retrieval_report.md`
- `docs/real_audit_source.html`
- `docs/real_audit_text.txt`
- `docs/real_weasyprint_http_check.json`
- `docs/real_weasyprint_layout_check.json`
- `docs/real_weasyprint_report.md`
- `docs/retrieval_pins_after.json`
- `docs/retrieval_pins_before.json`
- `tests/fixtures/fresh_results.json`
- `tests/fixtures/fresh_set.json`
- `tests/fixtures/heldout_results.json`
- `tests/fixtures/heldout_set.json`
- `tests/fixtures/labelled_provision_analysis.json`
- `tests/fixtures/labelled_results.json`
- `tests/fixtures/labelled_set.json`
- `tests/fixtures/llm_credit_scoring.json`
- `tests/fixtures/llm_credit_scoring_v2.json`
- `tests/fixtures/llm_fraud_detector.json`
- `tests/fixtures/llm_fraud_detector_v2.json`
- `tests/fixtures/llm_spam_filter.json`
- `tests/fixtures/llm_spam_filter_v2.json`
- `tests/fixtures/offline_heldout_rescoring.json`
- `tests/fixtures/qa_questions.json`
- `scripts/analyse_labelled_provisions.py` (implementation/reproducibility source)
- `scripts/check_heldout_article5_pin.py` (implementation/reproducibility source)
- `scripts/diagnose_classification_context.py` (implementation/reproducibility source)
- `scripts/eval_retrieval.py` (implementation/reproducibility source)
- `scripts/measure_prohibition_context.py` (implementation/reproducibility source)
- `scripts/rescore_heldout_offline.py` (implementation/reproducibility source)
- `scripts/run_bias_demo.py` (implementation/reproducibility source)
- `scripts/run_demo_data.py` (implementation/reproducibility source)
- `scripts/run_drift_demo.py` (implementation/reproducibility source)
- `scripts/run_labelled_eval.py` (implementation/reproducibility source)
- `../AGENTS.md`, `../README.md`, `README.md` (rules/docs; claims distinguished above)
- `requirements.txt`, `dashboard/package.json`, `dashboard/package-lock.json`, `docker-compose.yml`, `Dockerfile.backend`, `dashboard/Dockerfile`, `.gitignore`, `.dockerignore`, `policies/default_policy.yaml` (source/config evidence)
- `argus/api/`, `argus/core/`, `argus/rag/`, `argus/db/`, `dashboard/src/`, `tests/test_*.py`, `tests/conftest.py` (implementation/test evidence)
- `logs/llm_usage.jsonl` (ignored historical runtime log, counted read-only)
- Current Postgres state (read-only SQL C08, not a saved fixture)

[VERIFIED: C11] Final scope: one new Markdown report only; no existing source, fixture, result/report, key, prompt, label or threshold was edited. No commit was made. Credential-pattern scan and eleven-section check are recorded by the finishing command output; git status identifies the report as untracked.
