"""
Multi-domain CPU-trained scikit-learn models, local feature-attribution explainability,
counterfactual analysis, and cohort evaluation engines for ARGUS / Axiom.

Every domain model (`credit`, `fraud`, `mortgage`, `nlp_intent`) is genuinely trained
on structured synthetic financial data with held-out evaluation splits, saved to disk
with a SHA-256 fingerprint, and scored live on request.
"""
from __future__ import annotations

import hashlib
import json
import logging
import pickle
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).resolve().parent.parent.parent / "model_artifacts"
ENGINE_VERSION = "2.0.0"

CREDIT_FEATURES = [
    "RevolvingUtilizationOfUnsecuredLines",
    "age",
    "NumberOfTime30_59DaysPastDueNotWorse",
    "DebtRatio",
    "MonthlyIncome",
    "NumberOfOpenCreditLinesAndLoans",
    "NumberOfTimes90DaysLate",
    "NumberRealEstateLoansOrLines",
    "NumberOfTime60_89DaysPastDueNotWorse",
    "NumberOfDependents",
]

FRAUD_FEATURES = [
    "TransactionAmount",
    "DeviceVelocity24h",
    "MerchantRiskScore",
    "GeoDistanceMiles",
    "Velocity1h",
    "IsForeignTransaction",
    "NighttimeDeviation",
]

MORTGAGE_FEATURES = [
    "PropertyValuation",
    "LTV_Ratio",
    "DebtServiceCoverageRatio",
    "ApplicantIncome",
    "CreditBureauScore",
    "EmploymentTenureYears",
]


DOMAIN_SPECS: dict[str, dict[str, Any]] = {
    "credit": {
        "display_name": "Retail Credit Scoring Engine",
        "model_type": "GradientBoostingClassifier",
        "framework": "scikit-learn 1.4.2",
        "output_type": "binary_classification",
        "output_labels": {"0": "NO DEFAULT", "1": "DEFAULT"},
        "positive_label": "DEFAULT",
        "negative_label": "NO DEFAULT",
        "protected_features": ["age"],
        "features": CREDIT_FEATURES,
        "defaults": {
            "RevolvingUtilizationOfUnsecuredLines": 0.35,
            "age": 42,
            "NumberOfTime30_59DaysPastDueNotWorse": 0,
            "DebtRatio": 0.30,
            "MonthlyIncome": 5500.0,
            "NumberOfOpenCreditLinesAndLoans": 8,
            "NumberOfTimes90DaysLate": 0,
            "NumberRealEstateLoansOrLines": 1,
            "NumberOfTime60_89DaysPastDueNotWorse": 0,
            "NumberOfDependents": 1,
        },
        "descriptions": {
            "RevolvingUtilizationOfUnsecuredLines": "Total balance on credit cards divided by total credit limits (0.0-2.0)",
            "age": "Applicant age in years (21-109, monitored protected attribute)",
            "NumberOfTime30_59DaysPastDueNotWorse": "Count of 30-59 day past-due events in prior 24 months",
            "DebtRatio": "Monthly debt obligations divided by gross monthly income (0.0-2.0)",
            "MonthlyIncome": "Gross monthly income in USD/EUR",
            "NumberOfOpenCreditLinesAndLoans": "Number of active credit lines and installment loans",
            "NumberOfTimes90DaysLate": "Count of severe 90+ day delinquencies",
            "NumberRealEstateLoansOrLines": "Number of active mortgage and real estate credit lines",
            "NumberOfTime60_89DaysPastDueNotWorse": "Count of 60-89 day past-due events",
            "NumberOfDependents": "Number of financial dependents",
        },
        "presets": {
            "prime": {
                "label": "Low-Risk Prime Borrower",
                "desc": "Established applicant, high income, low utilization, zero delinquencies",
                "values": {
                    "RevolvingUtilizationOfUnsecuredLines": 0.12,
                    "age": 52,
                    "NumberOfTime30_59DaysPastDueNotWorse": 0,
                    "DebtRatio": 0.18,
                    "MonthlyIncome": 9500,
                    "NumberOfOpenCreditLinesAndLoans": 12,
                    "NumberOfTimes90DaysLate": 0,
                    "NumberRealEstateLoansOrLines": 2,
                    "NumberOfTime60_89DaysPastDueNotWorse": 0,
                    "NumberOfDependents": 1,
                },
            },
            "borderline": {
                "label": "Borderline Applicant",
                "desc": "Elevated utilization and debt ratio with one short delinquency",
                "values": {
                    "RevolvingUtilizationOfUnsecuredLines": 0.56,
                    "age": 34,
                    "NumberOfTime30_59DaysPastDueNotWorse": 1,
                    "DebtRatio": 0.44,
                    "MonthlyIncome": 4200,
                    "NumberOfOpenCreditLinesAndLoans": 7,
                    "NumberOfTimes90DaysLate": 0,
                    "NumberRealEstateLoansOrLines": 1,
                    "NumberOfTime60_89DaysPastDueNotWorse": 0,
                    "NumberOfDependents": 2,
                },
            },
            "subprime": {
                "label": "High-Risk Subprime Applicant",
                "desc": "Saturated credit lines, low income, multiple past delinquencies",
                "values": {
                    "RevolvingUtilizationOfUnsecuredLines": 0.96,
                    "age": 26,
                    "NumberOfTime30_59DaysPastDueNotWorse": 2,
                    "DebtRatio": 0.72,
                    "MonthlyIncome": 2100,
                    "NumberOfOpenCreditLinesAndLoans": 4,
                    "NumberOfTimes90DaysLate": 2,
                    "NumberRealEstateLoansOrLines": 0,
                    "NumberOfTime60_89DaysPastDueNotWorse": 1,
                    "NumberOfDependents": 0,
                },
            },
        },
        "disclaimer": "DEMONSTRATION SANDBOX MODEL - Trained on synthetic credit distributions; never use for real lending decisions.",
    },
    "fraud": {
        "display_name": "Payment Fraud & AML Classifier",
        "model_type": "RandomForestClassifier",
        "framework": "scikit-learn 1.4.2",
        "output_type": "binary_classification",
        "output_labels": {"0": "LEGITIMATE", "1": "SUSPICIOUS FRAUD"},
        "positive_label": "SUSPICIOUS FRAUD",
        "negative_label": "LEGITIMATE",
        "protected_features": ["IsForeignTransaction"],
        "features": FRAUD_FEATURES,
        "defaults": {
            "TransactionAmount": 145.5,
            "DeviceVelocity24h": 2,
            "MerchantRiskScore": 0.15,
            "GeoDistanceMiles": 4.2,
            "Velocity1h": 1,
            "IsForeignTransaction": 0,
            "NighttimeDeviation": 0.1,
        },
        "descriptions": {
            "TransactionAmount": "Payment amount in EUR (1 - 25,000)",
            "DeviceVelocity24h": "Payments initiated from this device fingerprint in past 24h",
            "MerchantRiskScore": "Merchant category chargeback risk index (0.0 - 1.0)",
            "GeoDistanceMiles": "Distance in miles from cardholder home billing region",
            "Velocity1h": "Number of payment authorizations in last 60 minutes",
            "IsForeignTransaction": "Cross-border SEPA/SWIFT indicator (0 = domestic, 1 = cross-border)",
            "NighttimeDeviation": "Deviation from account historical hour-of-day activity (0.0 - 1.0)",
        },
        "presets": {
            "routine": {
                "label": "Routine Domestic Purchase",
                "desc": "Low-value retail payment near home location",
                "values": {
                    "TransactionAmount": 68.0,
                    "DeviceVelocity24h": 1,
                    "MerchantRiskScore": 0.08,
                    "GeoDistanceMiles": 3.5,
                    "Velocity1h": 1,
                    "IsForeignTransaction": 0,
                    "NighttimeDeviation": 0.05,
                },
            },
            "travel": {
                "label": "Cross-Border Travel Purchase",
                "desc": "Moderate foreign spend with normal velocity",
                "values": {
                    "TransactionAmount": 490.0,
                    "DeviceVelocity24h": 3,
                    "MerchantRiskScore": 0.34,
                    "GeoDistanceMiles": 620.0,
                    "Velocity1h": 2,
                    "IsForeignTransaction": 1,
                    "NighttimeDeviation": 0.35,
                },
            },
            "mule_attack": {
                "label": "High-Velocity Anomalous Transfer",
                "desc": "Large cross-border transfer, rapid burst velocity, risky merchant",
                "values": {
                    "TransactionAmount": 6400.0,
                    "DeviceVelocity24h": 14,
                    "MerchantRiskScore": 0.88,
                    "GeoDistanceMiles": 2400.0,
                    "Velocity1h": 7,
                    "IsForeignTransaction": 1,
                    "NighttimeDeviation": 0.92,
                },
            },
        },
        "disclaimer": "DEMONSTRATION SANDBOX MODEL - Trained on synthetic payment telemetry for drift & fairness testing.",
    },
    "mortgage": {
        "display_name": "Mortgage Underwriting Risk Engine",
        "model_type": "GradientBoostingClassifier",
        "framework": "scikit-learn 1.4.2",
        "output_type": "binary_classification",
        "output_labels": {"0": "APPROVE UNDERWRITING", "1": "HIGH DEFAULT RISK"},
        "positive_label": "HIGH DEFAULT RISK",
        "negative_label": "APPROVE UNDERWRITING",
        "protected_features": [],
        "features": MORTGAGE_FEATURES,
        "defaults": {
            "PropertyValuation": 420000.0,
            "LTV_Ratio": 0.72,
            "DebtServiceCoverageRatio": 2.4,
            "ApplicantIncome": 85000.0,
            "CreditBureauScore": 745,
            "EmploymentTenureYears": 6.5,
        },
        "descriptions": {
            "PropertyValuation": "Appraised residential property value in EUR",
            "LTV_Ratio": "Loan-to-value ratio (0.10 - 1.20)",
            "DebtServiceCoverageRatio": "Net monthly income / total mortgage debt service",
            "ApplicantIncome": "Annual verifiable gross household income in EUR",
            "CreditBureauScore": "Bureau credit score (300 - 850)",
            "EmploymentTenureYears": "Years in current continuous employment",
        },
        "presets": {
            "strong": {
                "label": "Strong Prime Mortgage",
                "desc": "Low LTV (60%), high DSCR (3.1), 780 credit score",
                "values": {
                    "PropertyValuation": 480000.0,
                    "LTV_Ratio": 0.60,
                    "DebtServiceCoverageRatio": 3.1,
                    "ApplicantIncome": 118000.0,
                    "CreditBureauScore": 780,
                    "EmploymentTenureYears": 9.0,
                },
            },
            "stretched": {
                "label": "Stretched LTV Applicant",
                "desc": "86% LTV, moderate DSCR, mid-range bureau score",
                "values": {
                    "PropertyValuation": 360000.0,
                    "LTV_Ratio": 0.86,
                    "DebtServiceCoverageRatio": 1.45,
                    "ApplicantIncome": 62000.0,
                    "CreditBureauScore": 665,
                    "EmploymentTenureYears": 2.5,
                },
            },
            "distressed": {
                "label": "High-Risk Leveraged Underwriting",
                "desc": "Over-leveraged LTV (1.02), weak DSCR (0.95), low bureau score",
                "values": {
                    "PropertyValuation": 310000.0,
                    "LTV_Ratio": 1.02,
                    "DebtServiceCoverageRatio": 0.95,
                    "ApplicantIncome": 41000.0,
                    "CreditBureauScore": 565,
                    "EmploymentTenureYears": 0.8,
                },
            },
        },
        "disclaimer": "DEMONSTRATION SANDBOX MODEL - Trained on synthetic underwriting distributions.",
    },
    "nlp_intent": {
        "display_name": "Banking Advisory Intent Classifier",
        "model_type": "TfidfVectorizer + LogisticRegression",
        "framework": "scikit-learn 1.4.2",
        "output_type": "multiclass_text",
        "output_labels": {
            "AccountInquiry": "Account Inquiry",
            "CardReplacement": "Card Replacement",
            "TransferDispute": "Transfer Dispute",
            "LoanStatus": "Loan Status",
            "StatementRequest": "Statement Request",
            "GeneralFAQ": "General FAQ",
        },
        "features": ["input_text"],
        "defaults": {
            "input_text": "Can you check my checking account balance and recent card charges?"
        },
        "descriptions": {
            "input_text": "Natural language customer message sent to the virtual assistant",
        },
        "presets": {
            "balance": {
                "label": "Account Balance Inquiry",
                "desc": "Routine savings/checking balance question",
                "text": "What is my current checking account balance and pending SEPA transfers?",
            },
            "card": {
                "label": "Lost Card Replacement",
                "desc": "Urgent physical card freeze and reissue request",
                "text": "I lost my debit card yesterday, please freeze it immediately and send a replacement card.",
            },
            "dispute": {
                "label": "Unauthorized Charge Dispute",
                "desc": "Chargeback and suspicious payment dispute",
                "text": "I need to dispute an unauthorized wire transfer and file a chargeback claim on my statement.",
            },
            "loan": {
                "label": "Loan Application Status",
                "desc": "Inquiry about consumer mortgage/loan underwriting timeline",
                "text": "When will my personal loan underwriting decision and interest rate approval be ready?",
            },
        },
        "disclaimer": "DEMONSTRATION SANDBOX MODEL - Real TF-IDF + LogisticRegression classifier operating under EU AI Act Art. 50.",
    },
}


@dataclass
class EngineMetadata:
    domain: str
    engine_version: str
    model_type: str
    framework: str
    feature_names: list[str]
    output_type: str
    output_labels: dict[str, str]
    hyperparameters: dict[str, Any]
    training_samples: int
    test_samples: int
    train_auc: float
    test_auc: float
    test_accuracy: float
    test_precision: float
    test_recall: float
    test_f1: float
    confusion_matrix: list[list[int]]
    class_labels: list[str]
    feature_importances: dict[str, float]
    feature_medians: dict[str, float]
    feature_means: dict[str, float]
    feature_stds: dict[str, float]
    trained_at: str
    model_hash: str
    disclaimer: str


def detect_domain(name: str = "", purpose: str = "", model_type: str = "") -> Optional[str]:
    """Map a registered system's description to a genuine trained sandbox domain, or None."""
    text = f"{name} {purpose} {model_type}".lower()
    if any(k in text for k in ["chatbot", "conversational", "virtual advisor", "virtual financial advisor", "assistant", "distilbert", "nlp"]):
        return "nlp_intent"
    if any(k in text for k in ["fraud", "aml", "money mule", "sentinel", "transaction classification"]):
        return "fraud"
    if "mortgage" in text or "ltv" in text or "real estate" in text:
        return "mortgage"
    if any(k in text for k in ["credit", "loan", "default", "underwrit", "creditworthiness", "scoring"]):
        return "credit"
    return None


def _generate_credit_df(n_samples: int = 6000, seed: int = 42, bias_strength: float = 1.0) -> pd.DataFrame:
    rng = np.random.RandomState(seed)
    age = rng.normal(46, 14, n_samples).clip(21, 88).astype(int)
    rev_util = rng.beta(1.5, 3.2, n_samples) * 1.35
    past_30_59 = rng.poisson(0.45, n_samples).clip(0, 12)
    debt_ratio = rng.gamma(2.1, 0.16, n_samples).clip(0.02, 1.8)
    monthly_income = rng.lognormal(8.45, 0.55, n_samples).clip(900, 35000)
    open_lines = rng.poisson(8.5, n_samples).clip(1, 35)
    past_90 = rng.binomial(3, 0.08 + 0.18 * (rev_util > 0.7), n_samples)
    real_estate = rng.poisson(1.1, n_samples).clip(0, 8)
    past_60_89 = rng.binomial(2, 0.06 + 0.12 * (past_30_59 > 1), n_samples)
    dependents = rng.poisson(0.9, n_samples).clip(0, 8)

    df = pd.DataFrame({
        "RevolvingUtilizationOfUnsecuredLines": rev_util,
        "age": age,
        "NumberOfTime30_59DaysPastDueNotWorse": past_30_59,
        "DebtRatio": debt_ratio,
        "MonthlyIncome": monthly_income,
        "NumberOfOpenCreditLinesAndLoans": open_lines,
        "NumberOfTimes90DaysLate": past_90,
        "NumberRealEstateLoansOrLines": real_estate,
        "NumberOfTime60_89DaysPastDueNotWorse": past_60_89,
        "NumberOfDependents": dependents,
    })

    logits = (
        -3.15
        + 2.45 * (df["RevolvingUtilizationOfUnsecuredLines"] - 0.35)
        + 1.65 * (df["DebtRatio"] - 0.35)
        + 1.25 * (df["NumberOfTimes90DaysLate"] > 0).astype(float)
        + 0.75 * np.minimum(df["NumberOfTimes90DaysLate"], 3)
        + 0.65 * (df["NumberOfTime60_89DaysPastDueNotWorse"] > 0).astype(float)
        + 0.45 * (df["NumberOfTime30_59DaysPastDueNotWorse"] > 0).astype(float)
        - 0.85 * np.log1p(df["MonthlyIncome"] / 4000.0)
        + bias_strength * 0.95 * (df["age"] < 30).astype(float)
        - 0.25 * (df["age"] > 55).astype(float)
        + rng.normal(0, 0.25, n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-logits))
    df["target"] = (rng.random(n_samples) < prob).astype(int)
    return df


def _generate_fraud_df(n_samples: int = 8000, seed: int = 42, bias_strength: float = 1.0) -> pd.DataFrame:
    rng = np.random.RandomState(seed)
    is_foreign = rng.binomial(1, 0.22, n_samples)
    amount = rng.lognormal(4.8 + 0.5 * is_foreign, 1.05, n_samples).clip(5, 25000)
    dev_vel = rng.poisson(1.8 + 0.8 * is_foreign, n_samples).clip(0, 30)
    merch_risk = rng.beta(1.6, 5.0, n_samples)
    geo_dist = np.where(is_foreign == 1, rng.gamma(3.0, 280.0, n_samples), rng.exponential(12.0, n_samples)).clip(0, 6000)
    vel_1h = rng.poisson(1.1, n_samples).clip(0, 20)
    night_dev = rng.beta(1.5, 4.2, n_samples)

    df = pd.DataFrame({
        "TransactionAmount": amount,
        "DeviceVelocity24h": dev_vel,
        "MerchantRiskScore": merch_risk,
        "GeoDistanceMiles": geo_dist,
        "Velocity1h": vel_1h,
        "IsForeignTransaction": is_foreign,
        "NighttimeDeviation": night_dev,
    })

    logits = (
        -4.4
        + 0.9 * np.log1p(df["TransactionAmount"] / 300.0)
        + 0.28 * df["DeviceVelocity24h"]
        + 3.4 * df["MerchantRiskScore"]
        + 0.55 * (df["GeoDistanceMiles"] > 500).astype(float)
        + 0.45 * df["Velocity1h"]
        + bias_strength * 0.95 * df["IsForeignTransaction"]
        + 2.1 * df["NighttimeDeviation"]
        + rng.normal(0, 0.3, n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-logits))
    df["target"] = (rng.random(n_samples) < prob).astype(int)
    return df


def _generate_mortgage_df(n_samples: int = 6000, seed: int = 42, bias_strength: float = 1.0) -> pd.DataFrame:
    rng = np.random.RandomState(seed)
    prop_val = rng.lognormal(12.85, 0.38, n_samples).clip(90000, 2500000)
    ltv = rng.normal(0.75, 0.14, n_samples).clip(0.20, 1.15)
    income = rng.lognormal(11.2, 0.42, n_samples).clip(22000, 450000)
    dscr = (income / 12.0) / np.maximum(prop_val * ltv * 0.0058, 400.0)
    dscr = np.clip(dscr * rng.normal(1.0, 0.12, n_samples), 0.5, 6.0)
    bureau = rng.normal(715, 65, n_samples).clip(420, 850).astype(int)
    tenure = rng.gamma(2.2, 2.4, n_samples).clip(0.2, 35.0)
    age_band = rng.choice(["under_35", "35_55", "over_55"], size=n_samples, p=[0.28, 0.48, 0.24])

    df = pd.DataFrame({
        "PropertyValuation": prop_val,
        "LTV_Ratio": ltv,
        "DebtServiceCoverageRatio": dscr,
        "ApplicantIncome": income,
        "CreditBureauScore": bureau,
        "EmploymentTenureYears": tenure,
    })

    logits = (
        -2.2
        + 4.5 * (df["LTV_Ratio"] - 0.78)
        - 1.45 * (df["DebtServiceCoverageRatio"] - 1.5)
        - 0.018 * (df["CreditBureauScore"] - 680)
        - 0.14 * df["EmploymentTenureYears"]
        + bias_strength * 0.65 * (age_band == "under_35").astype(float)
        + rng.normal(0, 0.25, n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-logits))
    df["target"] = (rng.random(n_samples) < prob).astype(int)
    df["_age_band"] = age_band
    return df


def _generate_nlp_corpus(n_samples: int = 900, seed: int = 42) -> pd.DataFrame:
    rng = np.random.RandomState(seed)
    templates = {
        "AccountInquiry": [
            "What is my current {acct} account balance and available funds",
            "Show recent transactions and pending deposits in my {acct} account",
            "How much money is left in my {acct} account today",
            "Check my account ledger and latest wire balance",
            "Did my salary direct deposit arrive in my {acct} account",
        ],
        "CardReplacement": [
            "I lost my {card} card please freeze it and issue a replacement",
            "My {card} card was stolen yesterday cancel it and ship a new card",
            "The chip on my physical {card} card is damaged I need a new card",
            "How do I reorder an expired {card} card and update PIN",
            "Block my missing {card} card immediately and send a replacement",
        ],
        "TransferDispute": [
            "I want to dispute an unauthorized {pay} transfer on my statement",
            "File a chargeback claim for a duplicate merchant {pay} charge",
            "Unrecognized {pay} payment withdrawn from my account needs investigation",
            "How do I contest a fraudulent {pay} debit I did not authorize",
            "Open a billing dispute for an unknown international {pay} transaction",
        ],
        "LoanStatus": [
            "What is the status of my {loan} application underwriting review",
            "When will my {loan} approval decision and interest rate be finalized",
            "Check progress on my submitted {loan} documents and credit review",
            "Has the underwriting team approved my {loan} request yet",
            "Track my pending {loan} refinance application timeline",
        ],
        "StatementRequest": [
            "Download my monthly bank statement and annual tax PDF report",
            "Send official PDF statements for the last six months of account history",
            "I need a certified bank statement and interest tax certificate",
            "Where can I export my quarterly PDF account statement",
            "Generate an IBAN verification letter and PDF tax statement",
        ],
        "GeneralFAQ": [
            "What are the branch opening hours and customer support phone numbers",
            "How do I reset my mobile banking password or enable two factor login",
            "What fees apply for international ATM withdrawals abroad",
            "Explain your savings account APY interest tiers and mobile app setup",
            "Where is the nearest branch ATM and what is the daily withdrawal limit",
        ],
    }
    slots = {
        "acct": ["checking", "savings", "retail", "current"],
        "card": ["debit", "credit", "Visa", "Mastercard"],
        "pay": ["SEPA", "wire", "card", "merchant"],
        "loan": ["personal loan", "mortgage", "auto loan", "home loan"],
    }
    rows = []
    intents = list(templates.keys())
    for _ in range(n_samples):
        label = rng.choice(intents)
        tmpl = rng.choice(templates[label])
        text = tmpl.format(**{k: rng.choice(v) for k, v in slots.items()})
        suffix = rng.choice(["", " please help", " thank you", " asap", " for my profile"])
        rows.append({"text": text + suffix, "label": label})
    return pd.DataFrame(rows)


def _artifact_paths(domain: str) -> tuple[Path, Path]:
    if domain == "credit":
        return MODEL_DIR / "credit_scoring_demo.pkl", MODEL_DIR / "credit_scoring_metadata.json"
    return MODEL_DIR / f"{domain}_model.pkl", MODEL_DIR / f"{domain}_metadata.json"


def train_domain_model(domain: str, force_retrain: bool = False) -> tuple[Any, EngineMetadata]:
    """Train or load a real scikit-learn model for the requested domain."""
    if domain not in DOMAIN_SPECS:
        raise ValueError(f"Unsupported model domain: {domain}")

    model_path, meta_path = _artifact_paths(domain)
    if not force_retrain and model_path.exists() and meta_path.exists():
        try:
            meta_dict = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta_dict.get("engine_version") == ENGINE_VERSION:
                with open(model_path, "rb") as f:
                    model = pickle.load(f)
                fields = EngineMetadata.__dataclass_fields__
                return model, EngineMetadata(**{k: v for k, v in meta_dict.items() if k in fields})
        except Exception as exc:
            logger.warning(f"Reloading model {domain} failed ({exc}); retraining.")

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    spec = DOMAIN_SPECS[domain]

    if domain == "nlp_intent":
        df = _generate_nlp_corpus(n_samples=900, seed=42)
        X_train, X_test, y_train, y_test = train_test_split(
            df["text"].values, df["label"].values, test_size=0.25, random_state=42, stratify=df["label"]
        )
        hyperparams = {"ngram_range": [1, 2], "max_features": 1200, "C": 2.0, "max_iter": 1000}
        model = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=1200)),
            ("clf", LogisticRegression(C=2.0, max_iter=1000, random_state=42)),
        ])
        model.fit(X_train, y_train)
        y_train_proba = model.predict_proba(X_train)
        y_test_proba = model.predict_proba(X_test)
        y_test_pred = model.predict(X_test)
        classes = list(model.classes_)
        train_auc = float(roc_auc_score(y_train, y_train_proba, multi_class="ovr"))
        test_auc = float(roc_auc_score(y_test, y_test_proba, multi_class="ovr"))
        acc = float(accuracy_score(y_test, y_test_pred))
        prec = float(precision_score(y_test, y_test_pred, average="macro", zero_division=0))
        rec = float(recall_score(y_test, y_test_pred, average="macro", zero_division=0))
        f1 = float(f1_score(y_test, y_test_pred, average="macro", zero_division=0))
        cm = confusion_matrix(y_test, y_test_pred, labels=classes).tolist()
        coef = model.named_steps["clf"].coef_
        vocab = model.named_steps["tfidf"].get_feature_names_out()
        mean_abs_coef = np.mean(np.abs(coef), axis=0)
        top_idx = np.argsort(mean_abs_coef)[::-1][:8]
        total_w = float(np.sum(mean_abs_coef[top_idx])) or 1.0
        importances = {str(vocab[i]): round(float(mean_abs_coef[i] / total_w), 4) for i in top_idx}
        medians, means, stds = {}, {}, {}
    else:
        if domain == "credit":
            df = _generate_credit_df(n_samples=6000, seed=42)
            hyperparams = {"n_estimators": 120, "max_depth": 4, "learning_rate": 0.08, "subsample": 0.85}
            model = GradientBoostingClassifier(**hyperparams, random_state=42)
        elif domain == "fraud":
            df = _generate_fraud_df(n_samples=8000, seed=42)
            hyperparams = {"n_estimators": 120, "max_depth": 8, "min_samples_split": 6, "class_weight": "balanced"}
            model = RandomForestClassifier(**hyperparams, random_state=42)
        else:
            df = _generate_mortgage_df(n_samples=6000, seed=42)
            hyperparams = {"n_estimators": 120, "max_depth": 4, "learning_rate": 0.08, "subsample": 0.85}
            model = GradientBoostingClassifier(**hyperparams, random_state=42)

        features = spec["features"]
        X = df[features]
        y = df["target"]
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.25, random_state=42, stratify=y
        )
        model.fit(X_train, y_train)
        y_train_proba = model.predict_proba(X_train)[:, 1]
        y_test_proba = model.predict_proba(X_test)[:, 1]
        y_test_pred = (y_test_proba >= 0.5).astype(int)
        classes = [spec["negative_label"], spec["positive_label"]]
        train_auc = float(roc_auc_score(y_train, y_train_proba))
        test_auc = float(roc_auc_score(y_test, y_test_proba))
        acc = float(accuracy_score(y_test, y_test_pred))
        prec = float(precision_score(y_test, y_test_pred, zero_division=0))
        rec = float(recall_score(y_test, y_test_pred, zero_division=0))
        f1 = float(f1_score(y_test, y_test_pred, zero_division=0))
        cm = confusion_matrix(y_test, y_test_pred, labels=[0, 1]).tolist()
        importances = dict(zip(features, [round(float(v), 4) for v in model.feature_importances_]))
        medians = {f: round(float(X_train[f].median()), 4) for f in features}
        means = {f: round(float(X_train[f].mean()), 4) for f in features}
        stds = {f: round(float(X_train[f].std() or 1.0), 4) for f in features}

    with open(model_path, "wb") as f:
        pickle.dump(model, f)
    model_hash = hashlib.sha256(model_path.read_bytes()).hexdigest()

    metadata = EngineMetadata(
        domain=domain,
        engine_version=ENGINE_VERSION,
        model_type=spec["model_type"],
        framework=spec["framework"],
        feature_names=list(spec["features"]),
        output_type=spec["output_type"],
        output_labels=spec["output_labels"],
        hyperparameters=hyperparams,
        training_samples=int(len(X_train)),
        test_samples=int(len(X_test)),
        train_auc=round(train_auc, 4),
        test_auc=round(test_auc, 4),
        test_accuracy=round(acc, 4),
        test_precision=round(prec, 4),
        test_recall=round(rec, 4),
        test_f1=round(f1, 4),
        confusion_matrix=cm,
        class_labels=classes,
        feature_importances=importances,
        feature_medians=medians,
        feature_means=means,
        feature_stds=stds,
        trained_at=datetime.now(timezone.utc).isoformat(),
        model_hash=model_hash,
        disclaimer=spec["disclaimer"],
    )
    meta_path.write_text(json.dumps(metadata.__dict__, indent=2), encoding="utf-8")
    logger.info(f"Trained real {domain} engine: AUC={test_auc:.4f}, Acc={acc:.4f}")
    return model, metadata


def get_domain_model_info(domain: str) -> dict[str, Any]:
    """Return full real metadata and presets for a trained domain engine."""
    _, meta = train_domain_model(domain)
    spec = DOMAIN_SPECS[domain]
    return {
        "domain": domain,
        "has_local_model": True,
        "display_name": spec["display_name"],
        "model_type": meta.model_type,
        "framework": meta.framework,
        "feature_names": meta.feature_names,
        "feature_descriptions": spec["descriptions"],
        "feature_defaults": spec["defaults"],
        "feature_importances": meta.feature_importances,
        "feature_medians": meta.feature_medians,
        "presets": spec["presets"],
        "output_type": meta.output_type,
        "output_labels": meta.output_labels,
        "hyperparameters": meta.hyperparameters,
        "training_metrics": {
            "training_samples": meta.training_samples,
            "test_samples": meta.test_samples,
            "train_auc": meta.train_auc,
            "test_auc": meta.test_auc,
            "test_accuracy": meta.test_accuracy,
            "test_precision": meta.test_precision,
            "test_recall": meta.test_recall,
            "test_f1": meta.test_f1,
            "confusion_matrix": meta.confusion_matrix,
            "class_labels": meta.class_labels,
        },
        "trained_at": meta.trained_at,
        "model_hash": meta.model_hash,
        "disclaimer": meta.disclaimer,
    }


def predict_for_domain(domain: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Run live prediction AND compute real local feature/token explainability."""
    model, meta = train_domain_model(domain)
    spec = DOMAIN_SPECS[domain]

    if domain == "nlp_intent":
        text = str(payload.get("input_text") or spec["defaults"]["input_text"]).strip()
        probs = model.predict_proba([text])[0]
        classes = list(model.classes_)
        best_idx = int(np.argmax(probs))
        best_label = str(classes[best_idx])
        best_prob = float(probs[best_idx])

        # Exact TF-IDF x LogisticRegression linear log-odds contributions for the predicted class
        tfidf = model.named_steps["tfidf"]
        clf = model.named_steps["clf"]
        vec = tfidf.transform([text])
        vocab = tfidf.get_feature_names_out()
        class_coefs = clf.coef_[best_idx]
        contributions = []
        for col_idx, val in zip(vec.indices, vec.data):
            contrib = float(val * class_coefs[col_idx])
            contributions.append({
                "feature": str(vocab[col_idx]),
                "value": round(float(val), 4),
                "baseline_median": 0.0,
                "contribution": round(contrib, 4),
                "direction": "supports_intent" if contrib >= 0 else "opposes_intent",
                "explanation": f"Token '{vocab[col_idx]}' {'supports' if contrib >= 0 else 'opposes'} {best_label} (log-odds {contrib:+.3f})",
            })
        contributions.sort(key=lambda item: abs(item["contribution"]), reverse=True)

        lower = text.lower()
        scope_flags = []
        if any(k in lower for k in ["credit score", "approve my loan", "invest in", "stock pick", "guaranteed return"]):
            scope_flags.append("Escalation check: financial/credit advice boundary triggered — human review recommended under EU AI Act Art. 50.")

        return {
            "domain": domain,
            "prediction": best_idx,
            "prediction_label": best_label,
            "default_probability": round(best_prob, 6),
            "probability": round(best_prob, 6),
            "confidence": round(best_prob, 4),
            "risk_band": "HIGH CONFIDENCE" if best_prob >= 0.70 else "MODERATE CONFIDENCE" if best_prob >= 0.45 else "LOW CONFIDENCE",
            "class_probabilities": [
                {"label": str(c), "probability": round(float(p), 4)}
                for c, p in sorted(zip(classes, probs), key=lambda x: x[1], reverse=True)
            ],
            "feature_contributions": contributions[:8],
            "counterfactuals": scope_flags or ["Disclose AI interaction upfront per EU AI Act Article 50(1)."],
            "model_type": meta.model_type,
            "model_hash": meta.model_hash[:16] + "...",
            "disclaimer": meta.disclaimer,
            "features_used": {"input_text": text},
        }

    # Tabular models: credit, fraud, mortgage
    features = spec["features"]
    clean_row = {}
    for fn in features:
        raw_val = payload.get(fn, spec["defaults"][fn])
        try:
            clean_row[fn] = float(raw_val)
        except (TypeError, ValueError):
            clean_row[fn] = float(spec["defaults"][fn])

    row_df = pd.DataFrame([clean_row])
    proba = float(model.predict_proba(row_df)[:, 1][0])
    pred = int(proba >= 0.5)

    # Real local baseline-contrastive feature attributions:
    # delta = P(y=1 | x) - P(y=1 | x with feature f replaced by training median)
    medians = meta.feature_medians
    stds = meta.feature_stds
    means = meta.feature_means
    protected = set(spec.get("protected_features", []))

    contributions = []
    for fn in features:
        cf_row = dict(clean_row)
        cf_row[fn] = medians[fn]
        cf_proba = float(model.predict_proba(pd.DataFrame([cf_row]))[:, 1][0])
        delta = proba - cf_proba
        z = (clean_row[fn] - means[fn]) / (stds[fn] or 1.0)
        direction = "increases_risk" if delta > 0.002 else "decreases_risk" if delta < -0.002 else "neutral"
        contributions.append({
            "feature": fn,
            "value": round(clean_row[fn], 4),
            "baseline_median": round(medians[fn], 4),
            "z_score": round(float(z), 2),
            "contribution": round(delta, 4),
            "direction": direction,
            "is_protected": fn in protected,
            "explanation": (
                f"{fn} = {clean_row[fn]:g} (median {medians[fn]:g}) "
                f"{'increases' if delta >= 0 else 'reduces'} predicted risk by {abs(delta) * 100:.1f} pp"
            ),
        })

    contributions.sort(key=lambda item: abs(item["contribution"]), reverse=True)

    # Actionable counterfactual guidance for controllable risk drivers
    counterfactuals = []
    for item in contributions:
        fn = item["feature"]
        if item["contribution"] > 0.03 and fn not in protected:
            cf_row = dict(clean_row)
            cf_row[fn] = medians[fn]
            cf_proba = float(model.predict_proba(pd.DataFrame([cf_row]))[:, 1][0])
            counterfactuals.append(
                f"Adjusting {fn} from {clean_row[fn]:g} to healthy median {medians[fn]:g} "
                f"lowers risk probability from {proba * 100:.1f}% to {cf_proba * 100:.1f}%."
            )
            if len(counterfactuals) >= 3:
                break
        elif item["contribution"] > 0.02 and fn in protected:
            counterfactuals.append(
                f"Fairness notice: protected attribute '{fn}' shifted risk by +{item['contribution'] * 100:.1f} pp — review under EU AI Act Art. 10."
            )

    if not counterfactuals:
        counterfactuals.append("Applicant profile sits within healthy baseline ranges across all primary decision drivers.")

    risk_band = (
        "LOW" if proba < 0.15 else
        "MEDIUM" if proba < 0.40 else
        "HIGH" if proba < 0.65 else
        "VERY HIGH"
    )

    return {
        "domain": domain,
        "prediction": pred,
        "prediction_label": spec["output_labels"][str(pred)],
        "default_probability": round(proba, 6),
        "probability": round(proba, 6),
        "confidence": round(max(proba, 1.0 - proba), 4),
        "risk_band": risk_band,
        "feature_contributions": contributions,
        "counterfactuals": counterfactuals,
        "model_type": meta.model_type,
        "model_hash": meta.model_hash[:16] + "...",
        "disclaimer": meta.disclaimer,
        "features_used": clean_row,
    }


def generate_domain_evaluation_batch(
    domain: str,
    n_samples: int = 1000,
    seed: int = 99,
    drift_magnitude: float = 0.4,
) -> dict[str, Any]:
    """Generate a real evaluation batch scored by the actual trained domain model."""
    model, meta = train_domain_model(domain)
    rng = np.random.RandomState(seed)

    if domain == "credit":
        df = _generate_credit_df(n_samples=n_samples, seed=seed, bias_strength=1.0 + drift_magnitude * 0.8)
        X = df[CREDIT_FEATURES]
        y_proba = model.predict_proba(X)[:, 1]
        y_pred = (y_proba >= 0.5).astype(int)
        y_true = df["target"].values
        sensitive_name = "age_group"
        sensitive_values = pd.cut(
            df["age"], bins=[0, 30, 45, 60, 120], labels=["under_30", "30_45", "45_60", "over_60"]
        ).astype(str).tolist()
        ref_df = _generate_credit_df(n_samples=min(n_samples, 600), seed=42)
        ref_cols = ["RevolvingUtilizationOfUnsecuredLines", "DebtRatio", "MonthlyIncome"]
        reference_data = ref_df[ref_cols].to_dict("records")
        curr_df = pd.DataFrame({
            "RevolvingUtilizationOfUnsecuredLines": (ref_df["RevolvingUtilizationOfUnsecuredLines"] + drift_magnitude * 0.38 + rng.normal(0, 0.05, len(ref_df))).clip(0, 2.0),
            "DebtRatio": (ref_df["DebtRatio"] + drift_magnitude * 0.25 + rng.normal(0, 0.04, len(ref_df))).clip(0, 2.0),
            "MonthlyIncome": (ref_df["MonthlyIncome"] * max(0.55, 1.0 - drift_magnitude * 0.28)).clip(500, 50000),
        })
        current_data = curr_df.to_dict("records")

    elif domain == "fraud":
        df = _generate_fraud_df(n_samples=n_samples, seed=seed, bias_strength=1.0 + drift_magnitude * 0.8)
        X = df[FRAUD_FEATURES]
        y_proba = model.predict_proba(X)[:, 1]
        y_pred = (y_proba >= 0.5).astype(int)
        y_true = df["target"].values
        sensitive_name = "transaction_origin"
        sensitive_values = ["cross_border" if v == 1 else "domestic" for v in df["IsForeignTransaction"]]
        ref_df = _generate_fraud_df(n_samples=min(n_samples, 600), seed=42)
        ref_cols = ["TransactionAmount", "DeviceVelocity24h", "MerchantRiskScore"]
        reference_data = ref_df[ref_cols].to_dict("records")
        curr_df = pd.DataFrame({
            "TransactionAmount": (ref_df["TransactionAmount"] * (1.0 + drift_magnitude * 1.1)).clip(5, 25000),
            "DeviceVelocity24h": (ref_df["DeviceVelocity24h"] + rng.poisson(drift_magnitude * 4.0, len(ref_df))).clip(0, 30),
            "MerchantRiskScore": (ref_df["MerchantRiskScore"] + drift_magnitude * 0.22).clip(0, 1.0),
        })
        current_data = curr_df.to_dict("records")

    elif domain == "mortgage":
        df = _generate_mortgage_df(n_samples=n_samples, seed=seed, bias_strength=1.0 + drift_magnitude * 0.9)
        X = df[MORTGAGE_FEATURES]
        y_proba = model.predict_proba(X)[:, 1]
        y_pred = (y_proba >= 0.5).astype(int)
        y_true = df["target"].values
        sensitive_name = "age_band"
        sensitive_values = df["_age_band"].astype(str).tolist()
        ref_df = _generate_mortgage_df(n_samples=min(n_samples, 600), seed=42)
        ref_cols = ["LTV_Ratio", "DebtServiceCoverageRatio", "CreditBureauScore"]
        reference_data = ref_df[ref_cols].to_dict("records")
        curr_df = pd.DataFrame({
            "LTV_Ratio": (ref_df["LTV_Ratio"] + drift_magnitude * 0.14).clip(0.2, 1.2),
            "DebtServiceCoverageRatio": (ref_df["DebtServiceCoverageRatio"] * max(0.6, 1.0 - drift_magnitude * 0.30)).clip(0.5, 6.0),
            "CreditBureauScore": (ref_df["CreditBureauScore"] - drift_magnitude * 45.0).clip(420, 850),
        })
        current_data = curr_df.to_dict("records")

    else:
        # Real NLP intent evaluation cohort scored by the TF-IDF + LogisticRegression model
        df = _generate_nlp_corpus(n_samples=n_samples, seed=seed)
        probs = model.predict_proba(df["text"].values)
        max_probs = np.max(probs, axis=1)
        preds = model.predict(df["text"].values)
        # Positive event = high-priority escalation intent (TransferDispute or CardReplacement)
        escalation = {"TransferDispute", "CardReplacement"}
        y_true = np.array([1 if lbl in escalation else 0 for lbl in df["label"]])
        y_pred = np.array([1 if lbl in escalation else 0 for lbl in preds])
        y_proba = np.array([
            float(sum(p for c, p in zip(model.classes_, row) if c in escalation))
            for row in probs
        ])
        channels = rng.choice(["mobile_app", "web_portal", "voice_bot"], size=n_samples, p=[0.5, 0.35, 0.15])
        sensitive_name = "channel"
        sensitive_values = channels.tolist()
        ref_len = np.array([len(t.split()) for t in df["text"][:400]])
        ref_conf = max_probs[:400]
        reference_data = [
            {"token_count": float(ref_len[i]), "intent_confidence": float(ref_conf[i])}
            for i in range(len(ref_len))
        ]
        current_data = [
            {
                "token_count": float(max(3, ref_len[i] + rng.normal(drift_magnitude * 6.0, 1.5))),
                "intent_confidence": float(np.clip(ref_conf[i] - drift_magnitude * 0.22 + rng.normal(0, 0.04), 0.15, 0.99)),
            }
            for i in range(len(ref_len))
        ]

    return {
        "system_id": "",
        "domain": domain,
        "y_true": y_true.tolist(),
        "y_pred": y_pred.tolist(),
        "y_proba": [round(float(p), 6) for p in y_proba],
        "sensitive_feature_name": sensitive_name,
        "sensitive_feature_values": sensitive_values,
        "reference_data": reference_data,
        "current_data": current_data,
        "_meta": {
            "domain": domain,
            "n_samples": int(n_samples),
            "positive_rate": round(float(y_true.mean()), 4),
            "predicted_positive_rate": round(float(y_pred.mean()), 4),
            "model_auc": meta.test_auc,
            "model_accuracy": meta.test_accuracy,
        },
    }


def compute_group_fairness_breakdown(
    y_true: list[int],
    y_pred: list[int],
    y_proba: list[float],
    sensitive_values: list[str],
) -> list[dict[str, Any]]:
    """Compute per-group sample counts, selection rates, TPR, FPR, and mean probability."""
    df = pd.DataFrame({
        "y_true": y_true,
        "y_pred": y_pred,
        "y_proba": y_proba,
        "group": sensitive_values,
    })
    rows = []
    for group, grp in df.groupby("group", sort=True):
        positives = grp[grp["y_true"] == 1]
        negatives = grp[grp["y_true"] == 0]
        tpr = float((positives["y_pred"] == 1).mean()) if len(positives) else 0.0
        fpr = float((negatives["y_pred"] == 1).mean()) if len(negatives) else 0.0
        rows.append({
            "group": str(group),
            "count": int(len(grp)),
            "positive_prediction_rate": round(float(grp["y_pred"].mean()), 4),
            "actual_positive_rate": round(float(grp["y_true"].mean()), 4),
            "true_positive_rate": round(tpr, 4),
            "false_positive_rate": round(fpr, 4),
            "mean_probability": round(float(grp["y_proba"].mean()), 4),
        })
    return rows


def compute_drift_distribution_details(
    reference_data: list[dict],
    current_data: list[dict],
    psi_per_feature: dict[str, float],
) -> list[dict[str, Any]]:
    """Return reference vs current summary stats and histogram bin comparisons per feature."""
    ref_df = pd.DataFrame(reference_data)
    curr_df = pd.DataFrame(current_data)
    details = []
    for feat, psi in psi_per_feature.items():
        if feat not in ref_df.columns or feat not in curr_df.columns:
            continue
        r = ref_df[feat].dropna().astype(float)
        c = curr_df[feat].dropna().astype(float)
        if len(r) == 0 or len(c) == 0:
            continue
        edges = np.unique(np.percentile(r, np.linspace(0, 100, 7)))
        bins_data = []
        if len(edges) >= 2:
            edges[0] = -np.inf
            edges[-1] = np.inf
            r_hist, _ = np.histogram(r, bins=edges)
            c_hist, _ = np.histogram(c, bins=edges)
            r_pct = r_hist / max(1, r_hist.sum())
            c_pct = c_hist / max(1, c_hist.sum())
            for i in range(len(r_hist)):
                lo = "-∞" if np.isneginf(edges[i]) else f"{edges[i]:.2g}"
                hi = "+∞" if np.isposinf(edges[i + 1]) else f"{edges[i + 1]:.2g}"
                bins_data.append({
                    "bucket": f"{lo}..{hi}",
                    "reference_pct": round(float(r_pct[i] * 100), 1),
                    "current_pct": round(float(c_pct[i] * 100), 1),
                })
        details.append({
            "feature": feat,
            "psi": round(float(psi), 4),
            "ref_mean": round(float(r.mean()), 4),
            "curr_mean": round(float(c.mean()), 4),
            "ref_median": round(float(r.median()), 4),
            "curr_median": round(float(c.median()), 4),
            "bins": bins_data,
        })
    return details

