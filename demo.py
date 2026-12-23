import httpx
import json
import time

# Step 1: Register Credit Scoring System (Apex Global Bank)
system_1 = {
    "name": "Apex Retail Credit Decisioning Engine v2.4",
    "purpose": "Evaluates retail loan default probability and creditworthiness for consumer credit applications at Apex Global Bank using applicant banking history, revolving credit utilization, and credit bureau scoring. Outputs binary credit approval recommendations and risk-adjusted pricing.",
    "owner_team": "Apex Retail Lending & Credit Risk AI",
    "owner_email": "credit-risk-ai@apexbank.com",
    "data_sources": ["core_banking_ledger", "schufa_credit_bureau", "open_banking_transactions", "applicant_payroll"],
    "affected_demographics": ["age", "income_bracket", "gender", "regional_jurisdiction"],
    "jurisdictions": ["EU", "EBA"]
}

client = httpx.Client(timeout=30)
response = client.post("http://127.0.0.1:8000/api/v1/registry/systems", json=system_1)
print("STEP 1 - Register Credit Scoring System (Apex Global Bank)")
print(f"Status: {response.status_code}")
result_1 = response.json()
print(json.dumps(result_1, indent=2))
system_1_id = result_1.get("system_id")
print(f"\n>>> CREDIT_SCORING_SYSTEM_ID = {system_1_id}\n")

# Step 2a: Register Fraud Detection System (Apex Global Bank)
system_2 = {
    "name": "Apex Sentinel Transaction Fraud & AML Shield",
    "purpose": "Real-time transaction classification engine for SEPA credit transfers, card payments, and SWIFT transactions. Detects fraudulent patterns, unauthorized card velocity, and AML money mule structuring, with automated transaction suspension.",
    "owner_team": "Apex Financial Crime & Fraud Operations",
    "owner_email": "fraud-defense@apexbank.com",
    "data_sources": ["realtime_sepa_stream", "device_fingerprints", "geolocation_telemetry", "merchant_category_codes"],
    "affected_demographics": ["cross_border_region", "transaction_velocity_tier"],
    "jurisdictions": ["EU", "FATF"]
}

response = client.post("http://127.0.0.1:8000/api/v1/registry/systems", json=system_2)
print("STEP 2a - Register Fraud Detection System (Apex Global Bank)")
print(f"Status: {response.status_code}")
result_2 = response.json()
print(json.dumps(result_2, indent=2))
system_2_id = result_2.get("system_id")
print(f"\n>>> FRAUD_DETECTION_SYSTEM_ID = {system_2_id}\n")

# Step 2b: Register Customer Service Chatbot (Apex Global Bank)
system_3 = {
    "name": "Apex Virtual Financial Advisor (Aura)",
    "purpose": "Conversational generative AI assistant embedded in the Apex Mobile Banking app. Provides natural language explanation of account transactions, answers savings and investment inquiries, and guides clients through digital banking services without executing credit decisions.",
    "owner_team": "Apex Digital Customer Channels",
    "owner_email": "aura-governance@apexbank.com",
    "data_sources": ["apex_knowledge_base", "banking_product_disclosures", "faq_catalogs"],
    "affected_demographics": [],
    "jurisdictions": ["EU"]
}

response = client.post("http://127.0.0.1:8000/api/v1/registry/systems", json=system_3)
print("STEP 2b - Register Customer Support Chatbot (Apex Global Bank)")
print(f"Status: {response.status_code}")
result_3 = response.json()
print(json.dumps(result_3, indent=2))
system_3_id = result_3.get("system_id")
print(f"\n>>> CHATBOT_SYSTEM_ID = {system_3_id}\n")

# Step 3: Verify all three systems are registered
print("\n" + "="*80)
print("STEP 3 - Verify All Systems Registered with Risk Tiers")
print("="*80)
response = client.get("http://127.0.0.1:8000/api/v1/registry/systems")
print(f"Status: {response.status_code}")
all_systems = response.json()
print(json.dumps(all_systems, indent=2))

# Save IDs for use in fairness evaluation
with open("system_ids.json", "w") as f:
    json.dump({
        "credit_scoring": system_1_id,
        "fraud_detection": system_2_id,
        "chatbot": system_3_id
    }, f, indent=2)

print("\n✓ System IDs saved to system_ids.json")
client.close()
