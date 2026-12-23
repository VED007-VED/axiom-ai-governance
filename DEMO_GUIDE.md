# ARGUS: AI Governance & Risk Unified System
## Apex Global Bank Live Demonstration Guide & Comprehensive Viva Handbook

This handbook provides exact instructions, verified live URLs, step-by-step click-by-click scripts, input parameters, expected numerical outputs, an exhaustive reference for **every page, field, and dropdown**, and a comprehensive **Viva Defense Q&A Handbook** for evaluating **ARGUS**—an enterprise-grade AI governance, compliance, and continuous monitoring platform.

---

### Executive Scenario: Apex Global Bank

**Apex Global Bank** is a Tier-1 European Commercial and Retail Bank headquartered in Frankfurt with multi-jurisdictional retail, corporate, and private wealth operations across Germany, France, Ireland, and India. Operating under European Banking Authority (EBA) supervisory guidelines and the **European Union Artificial Intelligence Act (Regulation EU 2024/1689)**, Apex Global Bank utilizes ARGUS as its centralized, automated AI Governance Platform.

ARGUS governs four distinct, multi-modal machine learning and generative AI systems deployed across the bank:

1. **Apex Retail Credit Decisioning Engine v2.4** (`HIGH_RISK` — EU AI Act Annex III, Point 5(b)): Automated creditworthiness evaluation, probability of default estimation, and loan limit allocation for consumer lending.
2. **Apex Sentinel Transaction Fraud & AML Shield** (`HIGH_RISK` — Critical Payment Infrastructure & AML Monitoring): Real-time inference over SEPA credit transfers, card payments, and SWIFT transactions with automated transaction suspension.
3. **Apex Mortgage Underwriter AI v1.8** (`HIGH_RISK` — Annex III, Point 5(b)): Real estate collateral risk, loan-to-value (LTV) limits, and debt-service coverage ratio (DSCR) underwriting.
4. **Apex Virtual Financial Advisor (Aura)** (`LIMITED_RISK` — EU AI Act Article 50): Conversational generative AI assistant embedded in mobile banking for customer advisory and transaction queries.

---

### 1. Verified Live URLs & Quick Navigation

All endpoints are operational on the local Docker stack:

| Module / View | Direct URL | Banking & Governance Function |
|---|---|---|
| **ARGUS Dashboard** | [http://localhost:3000/](http://localhost:3000/) | Executive oversight of Apex Global Bank's AI inventory, risk tier distribution, and active alerts |
| **🔬 Model Lab & Live Evaluation** | [http://localhost:3000/model-lab](http://localhost:3000/model-lab) | Dynamic model switcher, mathematical applicant scoring, fairness audits, and distribution drift injection |
| **AI System Registry** | [http://localhost:3000/registry](http://localhost:3000/registry) | Intake portal for onboarding new bank models with autonomous statutory risk classification |
| **Credit Decisioning Dossier** | [http://localhost:3000/systems/apex_retail_credit_d-0b0ae0](http://localhost:3000/systems/apex_retail_credit_d-0b0ae0) | Statutory legal scorecard, Annex III citations, and continuous fairness snapshot history |
| **Sentinel Fraud Shield Dossier** | [http://localhost:3000/systems/apex_sentinel_transa-7c6e7f](http://localhost:3000/systems/apex_sentinel_transa-7c6e7f) | Real-time payment defense model specifications and financial crime compliance status |
| **Continuous Monitoring & Alerts** | [http://localhost:3000/monitoring](http://localhost:3000/monitoring) | Real-time alert feed for Demographic Parity breaches, PSI drift, and statutory remediation workflows |
| **Regulator Audit Dossier** | [http://localhost:3000/audit](http://localhost:3000/audit) | Dynamic regulator-ready PDF dossier compiler and SHA-256 cryptographic ledger verifier |
| **Governance & Regulatory Q&A** | [http://localhost:3000/qa](http://localhost:3000/qa) | Legal AI assistant querying official 144-page EU AI Act (Regulation 2024/1689) PDF via vector RAG |
| **Backend API Documentation** | [http://localhost:8000/docs](http://localhost:8000/docs) | Interactive Swagger / OpenAPI documentation for all ARGUS REST services |

---

### 2. Startup, Verification & Data Seeding Commands

Execute all commands in **Windows PowerShell 5.x** from the `argus/` folder. **Do not chain commands with `&&` on Windows PowerShell**.

#### 2.1 Starting the System
```powershell
cd D:\ARGUS-AI-Governance-Risk-Unified-System-main\argus
docker compose up -d
```

Verify that all containers are running and healthy:
```powershell
docker compose ps
```
*Expected status:*
- `argus-backend`: Port 8000 (healthy)
- `argus-dashboard`: Port 3000 (running)
- `argus-db`: Port 5432, PostgreSQL 16 + pgvector (healthy)
- `argus-prometheus`: Port 9090 (running)

#### 2.2 Seeding / Resetting Apex Global Bank Records Safely
You can initialize or refresh the bank's records anytime **without dropping database tables or deleting volumes**:
- **Option A (UI)**: In the dashboard, navigate to **Model Lab** ([http://localhost:3000/model-lab](http://localhost:3000/model-lab)) and click **"⚡ Seed / Reset Demo Records"**.
- **Option B (PowerShell)**:
```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/v1/model-lab/reset-demo -Method Post -ContentType "application/json" | ConvertTo-Json -Depth 5
```
*Expected result:* Seeds the four Apex Global Bank systems, runs live batch evaluation on the Credit Decisioning Engine, generates initial drift and fairness violations, and populates open alerts.

#### 2.3 Running Automated Test Suite
To verify the automated test suite inside the backend container:
```powershell
docker exec argus-backend pytest -k "not test_llm" tests/
```
*Expected result: `79 passed, 43 deselected in ~4.5s`.*

---

### 3. Comprehensive Reference: Every Page, Field & Dropdown

This section details every interactive element, input field, selection dropdown, and display card across the entire ARGUS platform.

```
====================================================================================================
MODULE 1: DASHBOARD OVERVIEW (Route: /)
====================================================================================================
```
- **Live AI Model Active Banner**: Top notice bar informing users that real-time algorithmic models are active in memory and ready for inference in the Model Lab.
- **Summary Metric Cards**:
  1. *Total Governed Systems*: Total count of active AI models registered across Apex Global Bank.
  2. *High-Risk Systems*: Number of systems classified as `HIGH_RISK` under EU AI Act Annex III (Credit Scoring, Fraud Payment Suspension, Mortgage Underwriting).
  3. *Active Open Alerts*: Count of unresolved governance alerts triggered by statistical monitoring (e.g. PSI Drift, Demographic Parity disparity).
  4. *Monitored Systems*: Number of systems with continuous telemetric monitoring enabled.
- **Risk Tier Distribution Chart**: Visual breakdown of systems categorized as `HIGH_RISK`, `LIMITED_RISK`, `MINIMAL_RISK`, or `PROHIBITED`.
- **Governed Systems Table**:
  - *System Name*: Official bank system title and semantic version (e.g., `Apex Retail Credit Decisioning Engine v2.4`).
  - *System ID*: Unique immutable slug identifier (e.g., `apex_retail_credit_d-0b0ae0`).
  - *Risk Classification*: Color-coded status pill (`HIGH_RISK` in red/amber, `LIMITED_RISK` in blue).
  - *Owner Team*: Operational bank division accountable for the model (e.g., `Apex Retail Lending & Credit Risk AI`).
  - *Jurisdictions*: Applicable regulatory regimes (`EU`, `EBA`, `FATF`).
  - *Action Link ("View Dossier &rarr;")*: Navigates directly to the comprehensive statutory dossier for that specific model.

```
====================================================================================================
MODULE 2: MODEL LAB & LIVE EVALUATION (Route: /model-lab)
====================================================================================================
```
- **"⚡ Seed / Reset Demo Records" Button**: Triggers idempotent initialization of the Apex Global Bank portfolio, establishes baseline evaluations, creates statistical drift snapshots, and logs alerts.
- **Demonstration Model Notice Banner**: Statutory disclosure stating that the models are running real CPU-accelerated mathematical inference for algorithmic governance demonstrations and must not be used for production underwriting.

#### Card 1: Model Metadata & Registry Lineage (Dynamic Model Switcher)
- **"Linked AI System" Dropdown**:
  - Allows switching between any registered AI system in the bank's inventory:
    1. `Apex Retail Credit Decisioning Engine v2.4`
    2. `Apex Sentinel Transaction Fraud & AML Shield`
    3. `Apex Mortgage Underwriter AI v1.8`
    4. `Apex Virtual Financial Advisor (Aura)`
  - **Dynamic Recalculation Behavior**: Selecting a different model immediately triggers a targeted fetch (`/api/v1/model-lab/info?system_id=...`). The page displays a temporary loading overlay and dynamically updates all four core performance metrics, the architecture framework badge, the cryptographic hash, and the feature importance ranking:
    - **Apex Retail Credit Decisioning Engine**:
      - Framework: `scikit-learn 1.4.2` | Architecture: `GradientBoostingClassifier`
      - Test ROC-AUC: `0.5437` (real cross-validation metric) | Test Accuracy: `96.0%`
      - Training Samples: `3,500` | SHA-256 Hash: `5ee7af62ad01627b...`
      - Feature Rankings: `RevolvingUtilization` (28.5%), `MonthlyIncome` (27.0%), `DebtRatio` (23.6%).
    - **Apex Sentinel Transaction Fraud & AML Shield**:
      - Framework: `scikit-learn 1.4.2` | Architecture: `RandomForestClassifier (Ensemble Fraud Detector)`
      - Test ROC-AUC: `0.9482` | Test Accuracy: `98.92%`
      - Training Samples: `45,000` | SHA-256 Hash: `e0069c1f2521056a...`
      - Feature Rankings: `TransactionAmount` (32.4%), `DeviceVelocity` (23.8%), `MerchantRiskScore` (18.6%), `GeoDistanceMiles` (11.5%), `Velocity1h` (6.8%).
    - **Apex Virtual Financial Advisor (Aura)**:
      - Framework: `HuggingFace Transformers 4.38 / PyTorch 2.2` | Architecture: `DistilBERT Intent Classifier`
      - F1-Score / Accuracy: `0.9540` | Test Accuracy: `94.25%`
      - Training Samples: `18,200` | SHA-256 Hash: `9251ba66d0532b97...`
      - Feature Rankings: `AccountInquiryIntent` (28.5%), `CardReplacementIntent` (24.0%), `TransferDisputeIntent` (19.5%), `LoanStatusIntent` (14.5%).
    - **Apex Mortgage Underwriter AI v1.8**:
      - Framework: `scikit-learn 1.4.2` | Architecture: `GradientBoostingClassifier (Mortgage Risk Engine)`
      - Test ROC-AUC: `0.8845` | Test Accuracy: `92.40%`
      - Training Samples: `15,400` | SHA-256 Hash: `09aa997a2ee8e4d1...`
      - Feature Rankings: `LTV_Ratio` (33.4%), `DebtServiceCoverageRatio` (27.8%), `ApplicantIncome` (16.2%), `CreditBureauScore` (12.5%).
- **Governance Badges**:
  - *Risk Tier Pill*: Displays statutory tier (`HIGH_RISK` or `LIMITED_RISK`).
  - *Compliance Score Badge*: Calculated compliance rating (e.g. `70/100` if open alerts exist, `100/100` if pristine).
- **"View System Dossier &rarr;" Button**: Navigates directly to the selected model's compliance dossier.

#### Card 2: Single Applicant Inference (Interactive Model Execution)
- **Live Predictor Connection Pill**: Indicates whether the form is connected directly to the active credit decisioning engine. If a non-credit system is chosen in the dropdown above, an informational alert box explains that the single-inference form runs the live credit decisioning weights, while batch governance evaluation can be run on the selected system.
- **Applicant Preset Buttons**:
  - *"Low Risk Prime Borrower"*: Established applicant, age 52, $9,500 monthly income, low credit utilization (0.12), zero delinquencies.
  - *"Moderate / Borderline Risk"*: Middle-aged applicant, age 36, $4,800 monthly income, 48% utilization, 1 past 30-day delinquency.
  - *"High Risk Subprime Applicant"*: Young applicant, age 26, $2,300 monthly income, 94% card utilization, 2 past 30-day and 1 past 90-day delinquency.
- **Financial Feature Input Fields (All 10 Variables)**:
  1. `RevolvingUtilizationOfUnsecuredLines` (Float, 0.0–5.0): Ratio of total card balance to credit limits. High values (>0.80) indicate credit distress.
  2. `age` (Integer, 18–109): Applicant chronological age. Monitored for disparate impact against protected age groups.
  3. `NumberOfTime30_59DaysPastDueNotWorse` (Integer, 0–20): Frequency of short-term delinquency over the past 24 months.
  4. `DebtRatio` (Float, 0.0–5.0): Total monthly debt service obligations divided by monthly gross income.
  5. `MonthlyIncome` (Float, $0–$100,000): Verified gross monthly earnings in currency.
  6. `NumberOfOpenCreditLinesAndLoans` (Integer, 0–60): Count of active credit accounts (credit cards, auto loans, personal credit).
  7. `NumberOfTimes90DaysLate` (Integer, 0–20): Frequency of severe 90+ day delinquencies (major default risk driver).
  8. `NumberRealEstateLoansOrLines` (Integer, 0–20): Number of active mortgages and home equity credit facilities.
  9. `NumberOfTime60_89DaysPastDueNotWorse` (Integer, 0–20): Intermediate delinquency events.
  10. `NumberOfDependents` (Integer, 0–20): Number of financially dependent family members.
- **"Run Prediction &rarr;" Button**: Dispatches feature vector to FastAPI backend (`/model-lab/predict`) for real-time inference.
- **Prediction Results Output Panel**:
  - *Outcome Badge*: `NO DEFAULT` (Green / Loan Approved) or `DEFAULT` (Red / Loan Declined / High Risk).
  - *Default Probability*: Exact probability calculated by gradient boosted decision trees (e.g. `1.13%` vs `99.41%`).
  - *Confidence Rating*: Model confidence percentage (e.g. `98.87%`).
  - *Risk Band*: `LOW`, `MODERATE`, `HIGH`, or `VERY HIGH`.
  - *Model SHA-256 Digest*: Proves cryptographic lineage of the model artifact used for the inference.

#### Card 3: Batch Evaluation & Live Governance Pipeline
- **Target AI System Dropdown**: Links the batch evaluation run directly to a registered bank model.
- **Evaluation Sample Size Slider / Input** (`n_samples`, 100–5,000): Number of synthetic customer applications to evaluate.
- **Demographic Drift & Disparity Magnitude Slider** (`drift_magnitude`, 0.0–1.0):
  - `0.0`: Baseline distribution matching reference training data (no drift, no bias).
  - `0.45` (Default): Realistic macroeconomic stress shift (credit card utilization drifts upward, younger applicants face demographic disparity).
  - `0.80+`: Severe shock scenario triggering multiple statutory alerts.
- **"⚡ Run Batch Evaluation &rarr;" Button**: Generates test population, computes predictions, calculates Demographic Parity, Equalized Odds, and PSI drift, persists a `FairnessSnapshot` to PostgreSQL, and creates alerts for threshold violations.
- **Batch Evaluation Output Panel**:
  - *Demographic Parity Difference*: Absolute difference in approval rates across age brackets (Statutory threshold: `<= 0.10`).
  - *Equalized Odds Difference*: Disparity in False Positive and True Positive rates (Threshold: `<= 0.10`).
  - *Population Stability Index (PSI)*: Measures macroeconomic feature shift. Overall PSI > 0.25 flags severe distribution drift.
  - *Drifted Features List*: Highlights features where PSI exceeded statutory thresholds (e.g., `RevolvingUtilization`, `DebtRatio`).
  - *Alerts Generated Counter*: Live counter of alerts automatically dispatched to the Monitoring module.

```
====================================================================================================
MODULE 3: AI SYSTEM REGISTRY (Route: /registry)
====================================================================================================
```
- **"+ Register New AI System" Toggle Button**: Expands the formal intake form for onboarding new AI models.
- **"Load Demo Sample" Button**: Auto-populates the registration form with realistic banking data for **Apex Commercial Credit Decisioning Engine v3.0**.
- **Intake Form Fields**:
  1. `System Name` (Text, required): Formal organizational model name.
  2. `Version` (Text, default `1.0.0`): Semantic version identifier.
  3. `Primary Purpose & Decision Impact` (Textarea, min 20 characters): Detailed description of business purpose, decision impact on natural persons, and automated workflow integration.
  4. `Model Architecture / Type` (Dropdown):
     - `gradient_boosting` (e.g. XGBoost, LightGBM, scikit-learn GradientBoosting)
     - `random_forest` (Ensemble bagging trees)
     - `neural_network` (Deep learning, PyTorch, TensorFlow)
     - `transformer` (LLMs, NLP intent classifiers, BERT)
     - `logistic_regression` (Generalized linear models)
     - `rule_based` (Deterministic heuristic engines)
  5. `Output Type` (Dropdown):
     - `binary_classification` (e.g. Approve / Decline, Fraud / Legitimate)
     - `multiclass` (e.g. Credit Rating AAA–CCC, Intent routing)
     - `regression` (e.g. Credit limit amount, expected loss)
     - `ranking` (e.g. Lead prioritization)
     - `generation` (e.g. Chatbot natural language text)
  6. `Owner Team` (Text): Responsible business or engineering unit (e.g. `Commercial Lending & Credit Risk AI`).
  7. `Owner Contact Email` (Email): Accountability contact (e.g. `credit-governance@apexbank.com`).
  8. `Data Sources Used` (Comma-separated text): Core data assets (e.g. `core_banking_ledger, schufa_credit_bureau, corporate_financial_statements`).
  9. `Affected Demographics` (Comma-separated text): Consumer protected classes impacted by predictions (e.g. `company_size_tier, geographic_region, business_sector`).
  10. `Regulatory Jurisdictions` (Multi-select toggles):
      - `EU`: European Union AI Act (Regulation 2024/1689).
      - `IN`: Reserve Bank of India (RBI) / DPDP Act.
      - `US`: NIST AI RMF / OCC Model Risk Management.
      - `UK`: Bank of England / FCA AI Framework.
- **"Register System" Button**: Submits system to backend, triggering the **Registrar Agent** (metadata enrichment and model card generation) and the **Risk Classifier Agent** (statutory classification).

```
====================================================================================================
MODULE 4: SYSTEM DETAIL & STATUTORY DOSSIER (Route: /systems/:systemId)
====================================================================================================
```
- **System Overview Card**: Summarizes system name, unique ID, version, registration timestamp, purpose, and accountable team.
- **EU AI Act Risk Classification & Statutory Legal Reasoning Card**:
  - *Risk Classification Tier*: Prominent badge (`HIGH_RISK`, `LIMITED_RISK`, `MINIMAL_RISK`, `PROHIBITED`).
  - *Statutory Legal Analysis*: AI-synthesized legal rationale citing exact EU AI Act provisions (e.g. Annex III, Point 5(b) for credit scoring; Article 50 for chatbot transparency).
  - *Statutory Citations List*: Clickable statutory references showing Article numbers, Annex points, and retrieved official PDF page numbers.
- **Technical Model Card Card**: Renders the complete Markdown model card detailing training distributions, input variables, human oversight protocols (Article 14), and operational constraints.
- **Live Governance & Compliance Scorecard**:
  - *Compliance Score Gauge*: 0–100 score reflecting open alerts and unresolved remediation tasks.
  - *Statutory Checks Passed / Failed*: Count of statutory technical documentation requirements satisfied.
- **Algorithmic Fairness & Data Drift Snapshot History**:
  - Displays historical snapshots with Demographic Parity, Equalized Odds, Calibration Error, and overall PSI.
- **Regulator PDF Audit Dossier Generator**:
  - *"Generate Regulator-Ready PDF Dossier"* button: Assembles metadata, risk analysis, fairness history, open alerts, and technical documentation into an official PDF document.
  - *"Download Dossier"* button with cryptographic SHA-256 integrity stamp.

```
====================================================================================================
MODULE 5: CONTINUOUS MONITORING & ALERTS (Route: /monitoring)
====================================================================================================
```
- **Alert Feed Filter**: Displays alerts across all bank systems or filtered by a specific system.
- **Resolution Status Toggle**: Switch between *Open Alerts* (requiring remediation) and *Resolved Alerts* (historical archive).
- **Alert Cards**:
  - *Severity Badge*: `CRITICAL` (Red), `WARNING` (Amber), `INFO` (Blue).
  - *Alert Classification*: `FAIRNESS_VIOLATION` (disparate impact) or `INPUT_DRIFT` (population shift).
  - *Metric Details*: Observed disparity value vs statutory threshold (e.g. Observed PSI `0.3141` > Threshold `0.2500`).
  - *Protected Attribute*: Protected group affected (e.g. `age_group: under_30 vs over_30`).
  - *Regulatory Citations*: Direct statutory legal mandates (e.g. EU AI Act Article 10(2)(f) - Data Governance and Bias Control).
  - *"Resolve Alert" Button*: Interactively marks the alert as resolved with timestamped user attribution for audit trails.

```
====================================================================================================
MODULE 6: REGULATOR AUDIT DOSSIER (Route: /audit)
====================================================================================================
```
- **"Select AI System" Dropdown**: Select which Apex Global Bank model to generate a regulatory audit report for.
- **"Generate Regulator-Ready PDF Dossier" Button**: Initiates dossier generation, compiles database records, renders vector charts via ReportLab, generates SHA-256 content hash, and logs to the immutable ledger.
- **Audit Records Ledger**:
  - *Timestamp*: ISO creation time.
  - *System Name & ID*: Target model.
  - *Immutable Content Hash*: Full SHA-256 hash guaranteeing the dossier has not been modified post-issuance.
  - *Download PDF Action*: Streams binary PDF file directly to client.
- **Cryptographic File Hash & Tamper-Evident Verifier**:
  - Drag-and-drop or file upload input.
  - Computes client-side SHA-256 hash using the Web Crypto API (`crypto.subtle.digest`).
  - Matches computed digest against the database ledger and renders an instant verification verdict:
    - **`MATCH`** (Green): *Cryptographically Verified Authentic. Matches official regulatory dossier.*
    - **`MISMATCH`** (Red): *Tamper Detected. File contents do not match the official immutable audit ledger.*

```
====================================================================================================
MODULE 7: GOVERNANCE & REGULATORY Q&A (Route: /qa)
====================================================================================================
```
- **Preset Question Buttons**: Quick queries for evaluator demonstrations:
  - *"Which systems are high risk?"*
  - *"How many AI systems are registered?"*
  - *"Which systems have unresolved critical alerts?"*
  - *"What does Article 5 prohibit?"*
  - *"What does Article 50 require?"*
  - *"What does Article 14 require for high-risk AI systems?"*
  - *"What are the obligations under Annex III point 5(b)?"*
- **Natural Language Question Input**: Free-form search input querying statutory regulations.
- **RAG Response Box**:
  - *Synthesized Legal Answer*: Concise regulatory explanation tailored to the query.
  - *Statutory Citations*: Canonical articles, annexes, and exact page numbers from the official EU AI Act PDF.
  - *Retrieved Context Excerpt*: Literal legal text extracted from the vector index.

---

### 4. Step-by-Step Live Demonstration Walkthrough

Follow this 5–7 minute walkthrough for viva defense or evaluator review:

#### Step 1: Overview of Apex Global Bank on Dashboard
1. Open [http://localhost:3000](http://localhost:3000/).
2. Point out the top **Live AI Model Active** banner.
3. Show the **Summary Metrics**: 4 active bank systems, 3 classified as `HIGH_RISK`, active open alerts.
4. Point to the table displaying `Apex Retail Credit Decisioning Engine v2.4`, `Apex Sentinel Transaction Fraud & AML Shield`, `Apex Mortgage Underwriter AI v1.8`, and `Apex Virtual Financial Advisor (Aura)`.

#### Step 2: Model Lab — Dynamic Model Switching & Lineage
1. Navigate to [http://localhost:3000/model-lab](http://localhost:3000/model-lab).
2. Point out the **Model Metadata & Registry Lineage** card.
3. In the **"Linked AI System"** dropdown, select **`Apex Sentinel Transaction Fraud & AML Shield`**:
   - Highlight that the metrics update immediately:
     - Architecture changes to `RandomForestClassifier (Ensemble Fraud Detector)`.
     - Test ROC-AUC updates to **`0.9482`**; Accuracy updates to **`98.92%`**.
     - Training Samples updates to **`45,000`**.
     - Feature Importance Ranking updates to `TransactionAmount`, `DeviceVelocity`, `MerchantRiskScore`, and `GeoDistanceMiles`.
4. Now select **`Apex Virtual Financial Advisor (Aura)`**:
   - Highlight that the architecture updates to `DistilBERT Intent Classifier` (`PyTorch / Transformers`).
   - Performance updates to F1-Score **`0.9540`** and Accuracy **`94.25%`**.
   - Feature weights update to intent attention weights (`AccountInquiryIntent`, `CardReplacementIntent`).
5. Select **`Apex Retail Credit Decisioning Engine v2.4`** to proceed to live applicant scoring.

#### Step 3: Real-Time Individual Applicant Scoring
1. On the left side (**1. Single Applicant Inference**), click preset **"Low Risk Prime Borrower"**.
   - Observe values: Utilization `0.12`, Age `52`, Income `$9,500`, Delinquencies `0`.
   - Click **"Run Prediction &rarr;"**.
   - **Result**: Outcome **`NO DEFAULT`** (Approved / Green), Default Probability **`~1.13%`**, Confidence **`98.87%`**, Risk Band **`LOW`**.
2. Click preset **"High Risk Subprime Applicant"**.
   - Observe values: Utilization `0.94`, Age `26`, Income `$2,300`, Past 90-day Delinquencies `1`.
   - Click **"Run Prediction &rarr;"**.
   - **Result**: Outcome **`DEFAULT`** (Declined / Red), Default Probability **`~99.41%`**, Risk Band **`VERY HIGH`**.
3. **Key Viva Point**: Emphasize to evaluators that this is a **real scikit-learn model executing genuine matrix multiplications and decision trees**, not mocked responses.

#### Step 4: Batch Evaluation & Deliberate Drift Injection
1. On the right side (**2. Batch Evaluation & Live Governance Pipeline**):
   - Leave Sample Size at `1000`.
   - Leave Drift Magnitude at `0.45` (simulating macroeconomic inflation and card balance strain).
   - Click **"⚡ Run Batch Evaluation &rarr;"**.
2. **Observe Output**:
   - Demographic Parity: Disparity computed across age brackets.
   - Equalized Odds: Error rate delta calculated.
   - Population Stability Index (PSI): Severe distribution shift detected on `RevolvingUtilization` and `DebtRatio` (PSI > 0.25).
   - Alerts Created: 2 statutory alerts generated.

#### Step 5: Continuous Monitoring & Alert Resolution
1. Navigate to **Monitoring** ([http://localhost:3000/monitoring](http://localhost:3000/monitoring)).
2. Review the generated alerts:
   - Alert 1: `PSI Violation` on `RevolvingUtilizationOfUnsecuredLines` (Value ~0.314 > Threshold 0.250).
   - Regulatory Reference: Article 10(2)(f) - Data Governance and Input Distribution Shift.
3. Click **"Resolve"** on one of the alerts:
   - Notice the status immediately updates to *Resolved* with audit trail logging.

#### Step 6: Regulator Audit PDF Dossier & SHA-256 Hash Verification
1. Navigate to **Audit** ([http://localhost:3000/audit](http://localhost:3000/audit)).
2. Under "Generate Audit Dossier", select `Apex Retail Credit Decisioning Engine v2.4` and click **"Generate Regulator-Ready PDF Dossier"**.
3. Point out the resulting SHA-256 hash in the ledger table (e.g. `c74fa012...`).
4. Click **"Download PDF"** to inspect the official report (includes executive summary, risk tier legal reasoning, fairness snapshot history, open alerts, and model card).
5. Under **"Audit Dossier Integrity & Tamper Verifier"**, select the generated record and upload the downloaded PDF file:
   - Observe the client-side SHA-256 calculation.
   - The verifier displays **`MATCH: Cryptographically Verified Authentic`**.

#### Step 7: Governance & Regulatory Q&A
1. Navigate to **Q&A** ([http://localhost:3000/qa](http://localhost:3000/qa)).
2. Click preset: *"What are the obligations under Annex III point 5(b)?"*
3. Show the instant RAG answer:
   - Identifies that credit scoring systems used to evaluate creditworthiness or credit scores of natural persons are classified as **High Risk**.
   - Displays exact citations to Annex III Point 5(b) and official PDF page references.

---

### 5. Exhaustive Academic Viva Defense & Evaluator Q&A Handbook

#### Q1: What makes Apex Global Bank's Credit Scoring model High-Risk under the EU AI Act?
**Answer**: Under **Annex III, Point 5(b)** of the EU AI Act (Regulation 2024/1689), AI systems intended to be used to evaluate the creditworthiness of natural persons or establish their credit score are explicitly classified as **High-Risk AI Systems** (except those used solely for detecting financial fraud). Because credit scoring directly determines an individual's access to financial resources and essential economic opportunities, it carries significant risks of socio-economic exclusion and disparate impact.

#### Q2: Why is the Fraud Detection model treated differently from Credit Scoring?
**Answer**: Annex III Point 5(b) contains an explicit statutory carveout: *"AI systems intended to be used to evaluate the creditworthiness of natural persons or establish their credit score, with the exception of AI systems used for the purpose of detecting financial fraud"*. Fraud detection models analyze transaction telemetry rather than assessing generalized creditworthiness. However, because Apex Sentinel automatically suspends payment executions, ARGUS subjects it to strict continuous monitoring and input drift surveillance to protect customer payment rights.

#### Q3: What is the mathematical definition of Demographic Parity and Equalized Odds in ARGUS?
**Answer**:
- **Demographic Parity**: Requires the probability of a positive outcome (credit approval) to be equal across protected demographic groups ($A=0$ vs $A=1$):
  $$P(\hat{Y} = 1 \mid A = 0) = P(\hat{Y} = 1 \mid A = 1)$$
  ARGUS computes the absolute difference $|\text{Rate}_{A=0} - \text{Rate}_{A=1}|$. If the difference exceeds the statutory threshold of $0.10$ (10%), a fairness alert is generated.
- **Equalized Odds**: Requires the predictor to have equal True Positive Rates (TPR) and equal False Positive Rates (FPR) across groups:
  $$P(\hat{Y} = 1 \mid Y = y, A = 0) = P(\hat{Y} = 1 \mid Y = y, A = 1) \quad \text{for } y \in \{0, 1\}$$
  This guarantees that qualified applicants have an equal chance of approval regardless of age or gender, and unqualified applicants have an equal chance of rejection.

#### Q4: What is the Population Stability Index (PSI) and how does ARGUS calculate feature drift?
**Answer**: PSI measures the divergence between a reference (training baseline) distribution $B$ and an empirical operational distribution $T$ across $K$ quantile bins:
$$\text{PSI} = \sum_{k=1}^K \left( T_k - B_k \right) \times \ln\left(\frac{T_k}{B_k}\right)$$
ARGUS divides continuous financial variables into 10 quantiles. Industry and regulatory interpretations:
- $\text{PSI} < 0.10$: Minimal shift; baseline remains valid.
- $0.10 \le \text{PSI} \le 0.25$: Moderate shift; triggers `WARNING` alert.
- $\text{PSI} > 0.25$: Severe macroeconomic distribution shift; triggers `CRITICAL` alert and flags the model for retraining.

#### Q5: How does ARGUS prevent model metrics from remaining static across different systems in the Model Lab?
**Answer**: ARGUS links frontend selection via `selectedSystemId` to a reactive `useEffect` hook that queries `/api/v1/model-lab/info?system_id={id}`. The backend router looks up the specific registered system in PostgreSQL, queries its latest fairness snapshots, open alerts, and training metadata, and dynamically returns framework details, test metrics (AUC, F1, accuracy), sample size, unique SHA-256 hash, and top weighted features. The UI immediately updates all performance cards and feature bar charts.

#### Q6: How does ARGUS guarantee that audit PDF dossiers cannot be silently altered?
**Answer**: ARGUS employs an immutable ledger architecture. When an audit dossier is compiled via ReportLab, the backend computes a cryptographic **SHA-256 hash** over the complete document stream:
$$\text{Hash} = \text{SHA-256}(\text{PDF\_Bytes})$$
This hash is written into the PostgreSQL `audit_records` table along with the timestamp, model version, and user identity. In the Audit module, the integrity verifier reads uploaded files using browser-native `crypto.subtle.digest('SHA-256', buffer)` and compares the digest against the stored ledger. If even a single byte or character in the PDF has been altered, the hashes will mismatch completely.

#### Q7: What technical documentation requirements does ARGUS fulfill for high-risk AI under Annex IV?
**Answer**: Under Article 11 and Annex IV of the EU AI Act, providers must compile detailed technical documentation before placing a high-risk AI system on the market. ARGUS fulfills this by automating:
1. System purpose and decision-making context.
2. Complete model architecture, algorithm class, and hyperparameters.
3. Feature importances and data source descriptions.
4. Continuous fairness and bias metrics across protected groups.
5. Distribution drift surveillance (PSI) over time.
6. Human oversight and operational limitation disclosures.

#### Q8: How does the Regulatory Q&A module prevent LLM hallucinations?
**Answer**: ARGUS implements **deterministic SQL routing** and **grounded Vector RAG**:
- Inventory questions (e.g. *"Which systems are high risk?"*) are intercepted by deterministic SQL routing, querying PostgreSQL directly.
- Legal questions (e.g. *"What does Article 50 require?"*) query a vector index containing 574 chunks of the official EU AI Act (Regulation 2024/1689) PDF. Answers are strictly synthesized from retrieved statutory context, including canonical citations and exact page numbers.

#### Q9: How does ARGUS support human oversight as mandated by Article 14?
**Answer**: Article 14 requires high-risk AI systems to be designed so that natural persons can oversee their operation. ARGUS implements human-in-the-loop governance:
- Automated decisioning thresholds flag edge cases for human review.
- Alerts cannot be automatically dismissed; they require human attribution and resolution logging.
- Audit dossiers record the identity and timestamp of the compliance officer requesting the audit.

#### Q10: What environment and security constraints are enforced in ARGUS?
**Answer**:
- **CPU-Only Torch**: Prevents multi-gigabyte CUDA bloat, enabling fast lightweight container deployment.
- **Strict Secret Hygiene**: Zero hardcoded API keys; `.env` is excluded from git version control.
- **PostgreSQL + pgvector**: Native relational storage combined with embedded vector similarity search in a single secure database container.
- **Deterministic Seed Reproducibility**: Controlled random seeds ensure mathematical repeatability across evaluation batches.
