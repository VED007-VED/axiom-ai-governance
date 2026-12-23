import httpx
import random
import time

BASE = "http://127.0.0.1:8000"

# Register Apex Global Bank systems
systems = [
    {
        "name": "Apex Retail Credit Decisioning Engine v2.4",
        "purpose": "Evaluates retail loan default probability and creditworthiness for consumer credit applications at Apex Global Bank using applicant banking history, revolving credit utilization, and credit bureau scoring. Outputs binary credit approval recommendations and risk-adjusted pricing.",
        "owner_team": "Apex Retail Lending & Credit Risk AI",
        "data_sources": ["core_banking_ledger", "schufa_credit_bureau", "open_banking_transactions", "applicant_payroll"],
        "affected_demographics": ["age", "income_bracket", "gender", "regional_jurisdiction"],
        "jurisdictions": ["EU", "EBA"]
    },
    {
        "name": "Apex Sentinel Transaction Fraud & AML Shield",
        "purpose": "Real-time transaction classification engine for SEPA credit transfers, card payments, and SWIFT transactions. Detects fraudulent patterns, unauthorized card velocity, and AML money mule structuring, with automated transaction suspension.",
        "owner_team": "Apex Financial Crime & Fraud Operations",
        "data_sources": ["realtime_sepa_stream", "device_fingerprints", "geolocation_telemetry", "merchant_category_codes"],
        "affected_demographics": ["cross_border_region", "transaction_velocity_tier"],
        "jurisdictions": ["EU", "FATF"]
    },
    {
        "name": "Apex Mortgage Underwriter AI v1.8",
        "purpose": "Underwrites residential and commercial real estate mortgages for Apex Global Bank. Computes loan-to-value (LTV) limits, debt-service coverage ratios (DSCR), and applicant repayment resilience under macroeconomic stress.",
        "owner_team": "Apex Real Estate & Mortgage Capital",
        "data_sources": ["property_valuation_cadastre", "tax_returns", "employment_contracts", "central_credit_register"],
        "affected_demographics": ["age", "family_status", "property_postal_code"],
        "jurisdictions": ["EU"]
    },
    {
        "name": "Apex Virtual Financial Advisor (Aura)",
        "purpose": "Conversational generative AI assistant embedded in the Apex Mobile Banking app. Provides natural language explanation of account transactions, answers savings and investment inquiries, and guides clients through digital banking services without executing credit decisions.",
        "owner_team": "Apex Digital Customer Channels",
        "data_sources": ["apex_knowledge_base", "banking_product_disclosures", "faq_catalogs"],
        "affected_demographics": [],
        "jurisdictions": ["EU"]
    }
]

ids = []

for s in systems:
    r = httpx.post(
        f"{BASE}/api/v1/registry/systems",
        json=s,
        timeout=30
    )

    data = r.json()

    sid = data.get("system_id", "unknown")
    risk = data.get("risk_tier", "unknown")

    ids.append(sid)

    print(f"Registered: {s['name']} -> {sid} [{risk}]")

    time.sleep(1)

credit_id = ids[0]

random.seed(42)

n = 600

age_groups = (
    ["under_30"] * 150
    + ["30_45"] * 150
    + ["45_60"] * 150
    + ["over_60"] * 150
)

y_true = []
y_pred = []
y_proba = []

for ag in age_groups:
    t = random.choice([0, 1])

    y_true.append(t)

    threshold = 0.45 if ag == "under_30" else 0.22

    p = 0 if random.random() < threshold else 1

    y_pred.append(p)

    y_proba.append(
        min(
            1.0,
            max(
                0.0,
                p * 0.8 + random.gauss(0.1, 0.05)
            )
        )
    )

ref = [
    {
        "RevolvingUtil": random.gauss(0.5, 0.15),
        "DebtRatio": random.gauss(0.3, 0.1),
        "MonthlyIncome": random.gauss(5000, 1000)
    }
    for _ in range(300)
]

curr = [
    {
        "RevolvingUtil": random.gauss(0.72, 0.15),
        "DebtRatio": random.gauss(0.48, 0.1),
        "MonthlyIncome": random.gauss(4200, 1000)
    }
    for _ in range(300)
]

eval_payload = {
    "system_id": credit_id,
    "y_true": y_true,
    "y_pred": y_pred,
    "y_proba": y_proba,
    "sensitive_feature_name": "age_group",
    "sensitive_feature_values": age_groups,
    "reference_data": ref,
    "current_data": curr
}

r = httpx.post(
    f"{BASE}/api/v1/monitoring/evaluate",
    json=eval_payload,
    timeout=60
)

result = r.json()

print(
    f"Fairness eval: {result.get('alerts_created', 0)} alerts created"
)

print(
    "Violations:",
    [v.get("metric") for v in result.get("violations", [])]
)

print("System IDs:", ids)

print(
    "Done. Use credit system_id for audit:",
    credit_id
)