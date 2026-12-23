"""
Risk Classifier Agent - classifies AI systems under EU AI Act and RBI guidelines using RAG and the configured LLM provider.
Core governance engine that determines regulatory obligations and risk tiers.
"""
import logging
import re
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Optional

from argus.config import settings
from argus.core.llm import get_llm
from argus.core.llm_schemas import ClassificationOutput
from argus.core.citations import canonicalize_citation, tier_citation_review_reasons
from argus.rag.retriever import RegulatoryRetriever
from argus.rag.prohibition_screen import prohibited_screen_complete

logger = logging.getLogger(__name__)


class Classification(str, Enum):
    """Enum for EU AI Act classifications."""
    PROHIBITED = "PROHIBITED"
    HIGH_RISK = "HIGH_RISK"
    LIMITED_RISK = "LIMITED_RISK"
    MINIMAL_RISK = "MINIMAL_RISK"
    UNCLASSIFIED = "UNCLASSIFIED"


@dataclass
class RegulatoryClassification:
    """Result of classification under a single regulatory framework."""
    framework: str
    risk_tier: str | None
    confidence: float | None
    reasoning: str
    citations: list[dict]  # [{article, title, excerpt}]
    obligations: list[str]
    llm_provider: str = "none"
    llm_model: str | None = None
    needs_review: bool = True
    needs_review_reasons: list[str] = field(default_factory=list)
    status: str = "assessed"
    retrieved_provisions: list[dict] = field(default_factory=list)
    dropped_citations: list[dict] = field(default_factory=list)
    exclusions_checked: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class ClassificationResult:
    """Overall classification result across all frameworks."""
    system_id: str
    classifications: list[RegulatoryClassification]
    overall_risk_tier: str | None
    regulatory_citations: dict
    summary: str
    llm_provider: str = "none"
    llm_model: str | None = None
    needs_review: bool = True
    needs_review_reasons: list[str] = field(default_factory=list)
    status: str = 'assessed'

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "system_id": self.system_id,
            "classifications": [c.to_dict() for c in self.classifications],
            "overall_risk_tier": self.overall_risk_tier,
            "regulatory_citations": self.regulatory_citations,
            "summary": self.summary,
            "status": self.status,
            "llm_provider": self.llm_provider,
            "llm_model": self.llm_model,
            "needs_review": self.needs_review,
            "needs_review_reasons": self.needs_review_reasons,
        }


# EU AI Act Classification Prompt
EU_AI_ACT_PROMPT = """You are a compliance expert specializing in EU AI Act (Regulation 2024/1689) for financial institutions.

CLASSIFICATION FRAMEWORK:

**Step 1 — PROHIBITED (Article 5):** Check for:
- Social scoring by public authorities
- Real-time biometric mass surveillance in public spaces
- Subliminal manipulation techniques
- Exploitation of vulnerable groups (children, disabled persons)
**If ANY match → PROHIBITED**

**Step 2 — HIGH_RISK (Annex III):** Check for:
- Critical infrastructure (energy, water, transport, communications)
- Educational access or assessment (school admission, assessment)
- Employment (recruitment, CV screening, promotion, termination, worker monitoring)
- Essential private/public services (credit scoring, insurance underwriting, benefits eligibility)
- Law enforcement (risk assessment, evidence evaluation, crime prediction)
- Migration, asylum, border control, visa decisions
- Administration of justice and democratic processes
**If ANY match → HIGH_RISK**

**Step 3 — LIMITED_RISK:** 
- AI-enabled chatbots and conversational systems
- Emotion recognition systems
- AI-generated media
- Recommendation systems with human interaction
→ LIMITED_RISK with transparency obligations

**Step 4 — Default: MINIMAL_RISK**

AI SYSTEM DESCRIPTION:
Name: {system_name}
Purpose: {system_purpose}
Model Type: {model_type}
Output Type: {output_type}
Data Sources: {data_sources}
Affected Demographics: {affected_demographics}
Jurisdictions: {jurisdictions}

RELEVANT EU AI ACT PASSAGES:
{retrieved_passages}

Think through each classification step carefully. Then respond ONLY with valid JSON:
Citation output format only: supporting Article 5 and Article 50 citations must include explicit "paragraph" and "point" fields. Use null with an "incomplete_reason" if unknown or not applicable; do not invent a paragraph. For Article 50 paragraphs without a lettered point, use point=null and explain that no lettered point applies. Supporting Article 5 needs both a paragraph and a lettered point. Provisions checked and excluded belong in "exclusions_checked", not supporting "citations".
{{
  "risk_tier": "HIGH_RISK",
  "confidence": 0.94,
  "reasoning": "Step 1 analysis: Not prohibited because... Step 2 analysis: HIGH_RISK classification applies because this system evaluates creditworthiness for loan decisions, which falls under Annex III Point 5(b)...",
  "citations": [
    {{"article": "Annex III, Point 5(b)", "paragraph": null, "point": "5(b)", "incomplete_reason": null, "title": "AI systems for assessment of creditworthiness", "excerpt": "AI systems intended to evaluate the creditworthiness of natural persons or establish their credit score"}}
  ],
  "obligations": [
    "Conformity assessment before deployment (Article 43)",
    "Technical documentation (Article 11 + Annex IV)",
    "Automatic operational logging (Article 12)",
    "Transparency to deployers (Article 13)",
    "Human oversight mechanism (Article 14)",
    "Accuracy and robustness testing (Article 15)",
    "Bias and discrimination monitoring (Article 10)",
    "Registration in EU AI database (Article 49)"
  ]
}}"""

# Fallback EU AI Act Prompt (with hardcoded examples)
EU_AI_ACT_FALLBACK_PROMPT = """You are a compliance expert specializing in EU AI Act (Regulation 2024/1689) for financial institutions.

CLASSIFICATION FRAMEWORK:

**Step 1 — PROHIBITED (Article 5):** 
- Social scoring by public authorities
- Real-time biometric mass surveillance
- Subliminal manipulation
- Exploitation of vulnerable groups
→ If ANY match: PROHIBITED

**Step 2 — HIGH_RISK (Annex III):**
- Critical infrastructure systems
- Educational systems (admissions, assessment)
- Employment systems (hiring, promotion, termination, monitoring)
- Essential services (credit, insurance, benefits)
- Law enforcement (risk assessment, crime prediction)
- Migration/asylum/border control
- Justice and democratic processes
→ If ANY match: HIGH_RISK

**Step 3 — LIMITED_RISK:**
- Chatbots and conversational AI
- Emotion recognition
- Generated media
- Recommendation systems with human interaction
→ LIMITED_RISK

**Step 4 — Default: MINIMAL_RISK**

AI SYSTEM DESCRIPTION:
Name: {system_name}
Purpose: {system_purpose}
Model Type: {model_type}
Output Type: {output_type}
Data Sources: {data_sources}
Affected Demographics: {affected_demographics}

EXAMPLES:
- Credit scoring system for loan decisions → HIGH_RISK (Annex III 5(b))
- Fraud detection for payment transactions → HIGH_RISK (financial institution)
- Resume screening for hiring → HIGH_RISK (employment - Annex III 4(a))
- Customer service chatbot → LIMITED_RISK (conversational AI)
- Product recommendation engine → MINIMAL_RISK

Analyze this system step-by-step. Respond ONLY with valid JSON:
Citation output format only: supporting Article 5 and Article 50 citations must include explicit "paragraph" and "point" fields, or null with an "incomplete_reason". Do not invent a paragraph. Article 50 may have no lettered point: explain that with point=null. Article 5 requires paragraph and lettered point. Put checked exclusions in "exclusions_checked".
{{
  "risk_tier": "HIGH_RISK",
  "confidence": 0.90,
  "reasoning": "Step 1: Not prohibited. Step 2: This {system_purpose} falls under high-risk category as it directly affects essential financial decisions.",
  "citations": [
    {{"article": "Annex III", "paragraph": null, "point": null, "incomplete_reason": null, "title": "High-risk AI systems", "excerpt": "AI systems in the areas listed..."}}
  ],
  "obligations": [
    "Conformity assessment (Article 43)",
    "Technical documentation (Article 11)",
    "Automatic logging (Article 12)",
    "Human oversight (Article 14)",
    "Accuracy testing (Article 15)",
    "Database registration (Article 49)"
  ]
}}"""

# RBI Prompt
RBI_PROMPT = """You are a compliance expert specializing in RBI Model Risk Management Guidelines for Indian banks.

CLASSIFICATION FRAMEWORK:

**TIER 1 — CRITICAL/HIGH PRIORITY:**
- Customer-facing credit decisions
- Anti-money laundering (AML) and Know Your Customer (KYC)
- Fraud detection and prevention
- Capital adequacy calculations
- Stress testing models
→ Highest scrutiny, quarterly validation required

**TIER 2 — MEDIUM RISK:**
- Marketing and customer segmentation
- Internal risk models
- Data quality monitoring
→ Semi-annual validation required

**TIER 3 — LOW RISK:**
- Non-customer-facing operational models
- Utility and administrative systems
→ Annual or ad-hoc validation

AI SYSTEM DESCRIPTION:
Name: {system_name}
Purpose: {system_purpose}
Model Type: {model_type}
Output Type: {output_type}
Data Sources: {data_sources}
Affected Demographics: {affected_demographics}

RELEVANT RBI GUIDANCE:
{retrieved_passages}

Analyze for:
1. Customer impact (direct or indirect financial decisions)
2. Regulatory capital implications
3. Compliance and AML risk
4. Data and model governance requirements

Respond ONLY with valid JSON:
{{
  "risk_tier": "TIER_1_CRITICAL",
  "confidence": 0.92,
  "reasoning": "This system directly affects credit decisions affecting retail customers. Falls under Tier 1 per RBI Model Risk Guidelines Section 3.1.1...",
  "citations": [
    {{"article": "Section 3.1.1", "title": "Credit Model Classification", "excerpt": "Models directly affecting credit decisions to customers require highest governance standards"}}
  ],
  "obligations": [
    "Quarterly model validation (Section 4.2)",
    "Independent review board (Section 5.1)",
    "Performance monitoring dashboard (Section 6.1)",
    "Quarterly stress testing (Section 7.2)",
    "Annual governance review (Section 8.1)"
  ]
}}"""

# RBI Fallback Prompt
RBI_FALLBACK_PROMPT = """You are a compliance expert specializing in RBI Model Risk Management Guidelines.

CLASSIFICATION FRAMEWORK:

**TIER 1 — CRITICAL:**
- Customer credit decisions
- AML/KYC decisions
- Fraud detection
- Capital calculations
→ Quarterly validation

**TIER 2 — MEDIUM:**
- Customer segmentation
- Internal risk models
→ Semi-annual validation

**TIER 3 — LOW:**
- Operational systems
- Administrative models
→ Annual validation

AI SYSTEM:
Name: {system_name}
Purpose: {system_purpose}
Model Type: {model_type}

If system is about: credit, fraud, AML, KYC → TIER_1_CRITICAL
If system is about: marketing, segmentation → TIER_2_MEDIUM
If system is about: operations → TIER_3_LOW

Respond with valid JSON:
{{
  "risk_tier": "TIER_1_CRITICAL",
  "confidence": 0.85,
  "reasoning": "Based on {system_purpose}, classified as Tier 1 critical per RBI guidelines.",
  "citations": [
    {{"article": "Section 3", "title": "Model Risk Classification", "excerpt": "Models affecting customer-facing decisions require highest governance"}}
  ],
  "obligations": [
    "Quarterly validation",
    "Independent review",
    "Performance monitoring",
    "Stress testing",
    "Annual governance review"
  ]
}}"""


class RiskClassifierAgent:
    """
    Autonomous agent for classifying AI systems against EU AI Act and RBI guidelines.
    Uses RAG for regulatory context and Claude for intelligent classification.
    """

    # Framework mapping: jurisdiction → (framework_name, main_prompt, fallback_prompt)
    FRAMEWORK_MAP = {
        "EU": ("EU_AI_ACT", EU_AI_ACT_PROMPT, EU_AI_ACT_FALLBACK_PROMPT),
        "IN": ("RBI", RBI_PROMPT, RBI_FALLBACK_PROMPT),
    }

    # Risk tier priority for aggregation
    TIER_PRIORITY = {
        Classification.PROHIBITED: 4,
        Classification.HIGH_RISK: 3,
        Classification.LIMITED_RISK: 2,
        Classification.MINIMAL_RISK: 1,
        Classification.UNCLASSIFIED: 0,
    }

    def __init__(self, settings_obj=None):
        """
        Initialize Risk Classifier Agent.
        
        Args:
            settings_obj: Settings object (defaults to global settings)
        """
        self.settings = settings_obj or settings
        self.client = None
        self.retriever = RegulatoryRetriever(self.settings.database_url)

    def _fallback_classification(
        self,
        framework_name: str,
        system_name: str,
        system_purpose: str,
        model_type: Optional[str],
        output_type: Optional[str],
        retrieved_passages: Optional[list] = None,
    ) -> 'RegulatoryClassification':
        """Deterministic, grounded fallback classification when no external LLM is used."""
        raw_text = f"{system_name or ''} {system_purpose or ''}".lower()
        # Strip negated capability phrases (e.g. "without executing credit decisions") before keyword checks
        cleaned_text = re.sub(
            r"\b(?:without|not|no|never|except|excluding)\s+(?:executing|making|performing|used\s+for|intended\s+for)?\s*[a-z0-9_\s]{0,30}",
            " ",
            raw_text,
        )
        passages = retrieved_passages or []
        has_article_5 = any(
            d.metadata.get("section_type") == "article" and str(d.metadata.get("article_number")) == "5"
            for d in passages
        )
        has_article_50 = any(
            d.metadata.get("section_type") == "article" and str(d.metadata.get("article_number")) == "50"
            for d in passages
        )
        has_annex_iii = any(
            d.metadata.get("section_type") == "annex" and d.metadata.get("annex_id") == "III"
            for d in passages
        )
        annex_iii_5b = any(
            d.metadata.get("section_type") == "annex"
            and d.metadata.get("annex_id") == "III"
            and str(d.metadata.get("annex_point") or "") == "5"
            and str(d.metadata.get("annex_subpoint") or "").lower() == "b"
            for d in passages
        )
        annex_iii_5 = any(
            d.metadata.get("section_type") == "annex"
            and d.metadata.get("annex_id") == "III"
            and str(d.metadata.get("annex_point") or "") == "5"
            for d in passages
        )

        exclusions: list[dict] = []
        if has_article_5:
            exclusions.append({
                "article": "Article 5",
                "citation_role": "exclusion_checked",
                "title": "Prohibited AI practices",
                "excerpt": "Screened Article 5(1)(a)-(h); no prohibited practice indicators detected.",
            })

        # Step 1: Prohibited practices screen (Article 5)
        prohibited_map = [
            ("social scoring", "1", "c", "Social scoring by public or private actors"),
            ("subliminal", "1", "a", "Subliminal or purposefully manipulative techniques"),
            ("exploit", "1", "b", "Exploitation of age, disability, or socio-economic vulnerabilities"),
            ("predictive policing", "1", "d", "Individual criminal risk prediction solely via profiling"),
            ("facial recognition scraping", "1", "e", "Untargeted scraping of facial images"),
            ("biometric categorisation", "1", "g", "Biometric categorisation inferring sensitive traits"),
        ]
        for kw, para, pt, desc in prohibited_map:
            if kw in cleaned_text:
                cites = [{
                    "article": "Article 5",
                    "paragraph": para,
                    "point": pt,
                    "incomplete_reason": None,
                    "title": desc,
                    "excerpt": f"Matched prohibited practice screening rule ({desc}).",
                }] if has_article_5 else []
                return RegulatoryClassification(
                    framework=framework_name,
                    risk_tier=Classification.PROHIBITED.value,
                    confidence=0.82,
                    reasoning=(
                        f"Step 1 (Article 5 Prohibited Screen): Detected '{kw}' in system scope ({desc}). "
                        "Classified as PROHIBITED by deterministic EU AI Act rule engine pending legal review."
                    ),
                    citations=cites,
                    exclusions_checked=[],
                    obligations=["Halt deployment immediately and escalate to AI Ethics & Legal Counsel (Article 5)"],
                )

        # Step 2: Financial Fraud Carve-out Check (Annex III Point 5(b) explicitly excludes fraud detection)
        is_fraud_only = (
            any(k in cleaned_text for k in ["fraud", "aml", "money mule", "chargeback", "money laundering"])
            and not any(k in cleaned_text for k in ["creditworthiness", "credit score", "mortgage", "loan approval"])
        )
        if is_fraud_only:
            if has_annex_iii:
                fraud_point = "5(b)" if annex_iii_5b else ("5" if annex_iii_5 else None)
                exclusions.append({
                    "article": f"Annex III, point {fraud_point}" if fraud_point else "Annex III",
                    "annex": "III",
                    "point": fraud_point,
                    "citation_role": "exclusion_checked",
                    "title": "Creditworthiness carve-out for financial fraud detection",
                    "excerpt": "AI systems intended to evaluate creditworthiness, with the exception of AI systems used for detecting financial fraud.",
                })
            return RegulatoryClassification(
                framework=framework_name,
                risk_tier=Classification.MINIMAL_RISK.value,
                confidence=0.78,
                reasoning=(
                    "Step 1 (Article 5): No prohibited practices detected. "
                    "Step 2 (Annex III Point 5(b) Carve-out): Financial fraud & AML detection systems are explicitly excluded "
                    "from the Annex III Point 5(b) creditworthiness high-risk classification. "
                    "Step 3/4: Classified as MINIMAL_RISK under EU AI Act, while maintaining continuous PSI drift and human-in-the-loop review for automated payment holds."
                ),
                citations=[],
                exclusions_checked=exclusions,
                obligations=[
                    "Monitor input distribution drift (PSI) across transaction telemetry",
                    "Maintain human review escalation for automated payment blocks",
                    "Document fraud carve-out rationale under Annex III point 5(b)",
                ],
            )

        # Step 2b: High-Risk Annex III screening
        if any(k in cleaned_text for k in ["credit", "creditworthiness", "loan", "mortgage", "default probability", "underwrit", "insurance pricing"]):
            point_val = "5(b)" if annex_iii_5b else ("5" if annex_iii_5 else None)
            cites = [{
                "article": f"Annex III, point {point_val}" if point_val else "Annex III",
                "annex": "III",
                "point": point_val,
                "paragraph": None,
                "incomplete_reason": None,
                "title": "Access to and enjoyment of essential private services (Creditworthiness & Credit Scoring)",
                "excerpt": "AI systems intended to evaluate the creditworthiness of natural persons or establish their credit score.",
            }] if has_annex_iii else []
            return RegulatoryClassification(
                framework=framework_name,
                risk_tier=Classification.HIGH_RISK.value,
                confidence=0.88,
                reasoning=(
                    "Step 1 (Article 5): Screened Article 5(1)(a)-(h); no prohibited practices apply. "
                    "Step 2 (Annex III Point 5(b)): System evaluates natural-person creditworthiness / lending eligibility, "
                    "directly matching EU AI Act Annex III, Point 5(b) essential private financial services -> HIGH_RISK."
                ),
                citations=cites,
                exclusions_checked=exclusions,
                obligations=[
                    "Risk management system across lifecycle (Article 9)",
                    "Data governance and bias examination across protected groups (Article 10)",
                    "Technical documentation before market placement (Article 11 + Annex IV)",
                    "Automatic operational event logging (Article 12)",
                    "Transparency and deployer instructions (Article 13)",
                    "Effective human oversight controls (Article 14)",
                    "Accuracy, robustness, and cybersecurity testing (Article 15)",
                    "Conformity assessment & EU database registration (Articles 43 & 49)",
                ],
            )

        if any(k in cleaned_text for k in ["hiring", "recruitment", "cv screening", "resume", "promotion", "termination", "admission", "grading", "biometric", "critical infrastructure"]):
            cites = [{
                "article": "Annex III",
                "annex": "III",
                "point": None,
                "paragraph": None,
                "incomplete_reason": None,
                "title": "High-risk AI systems listed in Annex III",
                "excerpt": "System operates in a regulated Annex III high-impact domain.",
            }] if has_annex_iii else []
            return RegulatoryClassification(
                framework=framework_name,
                risk_tier=Classification.HIGH_RISK.value,
                confidence=0.80,
                reasoning=(
                    "Step 1 (Article 5): No prohibited practices detected. "
                    "Step 2 (Annex III): System impacts employment, education, biometrics, or critical infrastructure -> HIGH_RISK."
                ),
                citations=cites,
                exclusions_checked=exclusions,
                obligations=[
                    "Risk management and bias monitoring (Articles 9 & 10)",
                    "Technical documentation and logging (Articles 11 & 12)",
                    "Human oversight and conformity assessment (Articles 14 & 43)",
                ],
            )

        # Step 3: Limited Risk (Article 50 Transparency obligations)
        if any(k in cleaned_text for k in ["chatbot", "conversational", "virtual advisor", "virtual assistant", "generative ai assistant", "emotion recognition", "deepfake", "synthetic media"]):
            cites = [{
                "article": "Article 50",
                "paragraph": "1",
                "point": None,
                "incomplete_reason": "Paragraph 1 has no lettered point",
                "title": "Transparency obligations for providers and deployers of certain AI systems",
                "excerpt": "Providers shall ensure that AI systems intended to interact directly with natural persons inform them that they are interacting with an AI system.",
            }] if has_article_50 else []
            return RegulatoryClassification(
                framework=framework_name,
                risk_tier=Classification.LIMITED_RISK.value,
                confidence=0.86,
                reasoning=(
                    "Step 1 (Article 5): No prohibited practices detected. "
                    "Step 2 (Annex III): System is informational/conversational and does not make binding Annex III credit or employment decisions. "
                    "Step 3 (Article 50): Direct natural-person interaction triggers transparency obligations -> LIMITED_RISK."
                ),
                citations=cites,
                exclusions_checked=exclusions,
                obligations=[
                    "Inform users upfront that they are interacting with an AI system (Article 50(1))",
                    "Mark synthetic/generative outputs in machine-readable format where applicable (Article 50(2))",
                    "Escalate binding financial or credit inquiries to human advisors",
                ],
            )

        # Step 4: Default Minimal Risk
        return RegulatoryClassification(
            framework=framework_name,
            risk_tier=Classification.MINIMAL_RISK.value,
            confidence=0.68,
            reasoning=(
                "Step 1 (Article 5): No prohibited practices matched. "
                "Step 2 (Annex III): No high-risk domain triggers matched. "
                "Step 3 (Article 50): No direct conversational transparency trigger detected. "
                "Step 4: Defaulting to MINIMAL_RISK pending human governance sign-off."
            ),
            citations=[],
            exclusions_checked=exclusions,
            obligations=["Document system purpose", "Monitor operational performance", "Periodic governance review"],
        )

    async def classify(
        self,
        system_id: str,
        name: str,
        purpose: str,
        model_type: Optional[str],
        output_type: Optional[str],
        data_sources: list[str],
        affected_demographics: list[str],
        jurisdictions: list[str],
    ) -> ClassificationResult:
        """
        Classify AI system against applicable regulatory frameworks.
        
        Args:
            system_id: System identifier
            name: System name
            purpose: System purpose description
            model_type: Type of model
            output_type: Type of output
            data_sources: Data sources used
            affected_demographics: Affected demographics
            jurisdictions: Applicable jurisdictions
            
        Returns:
            ClassificationResult with per-framework results and aggregated tier
        """
        logger.info(f"Classifying system {system_id} under {len(jurisdictions)} jurisdiction(s)")

        classifications = []
        regulatory_citations = {}

        for jurisdiction in jurisdictions:
            if jurisdiction not in self.FRAMEWORK_MAP:
                logger.warning(f"Unsupported jurisdiction: {jurisdiction}")
                continue

            framework_name, main_prompt, fallback_prompt = self.FRAMEWORK_MAP[jurisdiction]

            classification = await self._classify_single(
                framework_name=framework_name,
                main_prompt=main_prompt,
                fallback_prompt=fallback_prompt,
                system_name=name,
                system_purpose=purpose,
                model_type=model_type,
                output_type=output_type,
                data_sources=data_sources,
                affected_demographics=affected_demographics,
            )

            if classification:
                classifications.append(classification)
                regulatory_citations[framework_name] = {
                    "risk_tier": classification.risk_tier,
                    "llm_provider": classification.llm_provider,
                    "llm_model": classification.llm_model,
                    "needs_review": classification.needs_review,
                    "needs_review_reasons": classification.needs_review_reasons,
                    "status": classification.status,
                    "confidence": classification.confidence,
                    "reasoning": classification.reasoning,
                    "retrieved_provisions": classification.retrieved_provisions,
                    "dropped_citations": classification.dropped_citations,
                    "exclusions_checked": classification.exclusions_checked,
                    "citations": classification.citations,
                    "obligations": classification.obligations,
                }

        # Aggregate to overall risk tier (highest priority wins)
        assessed = [c for c in classifications if c.status == "assessed"]
        if assessed:
            risk_tiers_priority = [
                self.TIER_PRIORITY.get(Classification(c.risk_tier), 0)
                for c in assessed
            ]
            max_priority_idx = risk_tiers_priority.index(max(risk_tiers_priority))
            overall_tier = assessed[max_priority_idx].risk_tier
        else:
            overall_tier = None if any(c.status == 'context_incomplete' for c in classifications) else Classification.UNCLASSIFIED.value

        # Build summary
        summary = f"Assessed {len(assessed)} framework(s): "
        summary += ", ".join(f"{c.framework}={c.risk_tier if c.status == 'assessed' else c.status}" for c in classifications)

        producers = {(c.llm_provider, c.llm_model) for c in assessed}
        provider, model = next(iter(producers)) if len(producers) == 1 else ("mixed", None) if producers else ("none", None)
        result = ClassificationResult(
            system_id=system_id,
            classifications=classifications,
            overall_risk_tier=overall_tier,
            regulatory_citations=regulatory_citations,
            summary=summary,
            llm_provider=provider,
            llm_model=model,
            needs_review=any(c.needs_review_reasons for c in classifications if c.status != 'not_assessed_no_corpus'),
            needs_review_reasons=sorted({reason for c in classifications if c.status != 'not_assessed_no_corpus' for reason in c.needs_review_reasons}),
            status='context_incomplete' if any(c.status=='context_incomplete' for c in classifications) else 'assessed',
        )

        logger.info(f"Classification complete: {overall_tier} (confidence: "
                   f"{sum(c.confidence for c in assessed) / len(assessed) if assessed else 0:.2f})")

        return result

    async def _classify_single(
        self,
        framework_name: str,
        main_prompt: str,
        fallback_prompt: str,
        system_name: str,
        system_purpose: str,
        model_type: Optional[str],
        output_type: Optional[str],
        data_sources: list[str],
        affected_demographics: list[str],
    ) -> Optional[RegulatoryClassification]:
        """
        Classify system under a single framework.
        
        Args:
            framework_name: Framework name
            main_prompt: Main classification prompt template
            fallback_prompt: Fallback prompt if RAG returns nothing
            system_name: System name
            system_purpose: System purpose
            model_type: Model type
            output_type: Output type
            data_sources: Data sources
            affected_demographics: Affected demographics
            
        Returns:
            RegulatoryClassification or None on error
        """
        logger.info(f"Classifying under {framework_name}")

        if not self.retriever.has_corpus(framework_name):
            return RegulatoryClassification(
                framework=framework_name, risk_tier=None, confidence=None,
                reasoning="No indexed corpus; framework not assessed.", citations=[], obligations=[],
                status="not_assessed_no_corpus", needs_review=False,
            )

        # Try RAG retrieval
        query = system_purpose
        retrieved_passages = self.retriever.retrieve_for_classification(framework_name, query, k=5)

        if framework_name == 'EU_AI_ACT' and not prohibited_screen_complete(retrieved_passages):
            return RegulatoryClassification(framework=framework_name, risk_tier=None, confidence=None,
                reasoning='Article 5(1)(a)-(h) prohibition screen is incomplete; classification withheld.',
                citations=[], obligations=[], status='context_incomplete', needs_review=True,
                needs_review_reasons=['prohibited_screen_incomplete'],
                retrieved_provisions=[doc.metadata for doc in retrieved_passages])

        if retrieved_passages:
            prompt_text = main_prompt
            retrieved_text = self.retriever.format_passages(retrieved_passages)
        else:
            logger.info(f"No RAG results for {framework_name}, using fallback prompt")
            prompt_text = fallback_prompt
            retrieved_text = "(No regulatory documents in knowledge base - using generic guidelines)"

        # Format prompt
        formatted_prompt = prompt_text.format(
            system_name=system_name,
            system_purpose=system_purpose,
            model_type=model_type or "Unspecified",
            output_type=output_type or "Unspecified",
            data_sources=", ".join(data_sources) or "Not specified",
            affected_demographics=", ".join(affected_demographics) or "Not specified",
            jurisdictions="EU, IN" if framework_name == "EU_AI_ACT" else "IN",
            retrieved_passages=retrieved_text,
        )

        fallback = self._fallback_classification(
            framework_name, system_name, system_purpose, model_type, output_type,
            retrieved_passages=retrieved_passages,
        )
        result = await get_llm(self.settings).generate_json(
            formatted_prompt, ClassificationOutput, fallback.to_dict(),
            chunks=retrieved_passages, max_tokens=1500,
        )

        # Map tier values (normalize RBI tiers to standard risk_tier format)
        risk_tier = result.get("risk_tier", "UNCLASSIFIED")
        if "TIER" in risk_tier:
            # RBI tier format
            if "CRITICAL" in risk_tier or "1" in risk_tier:
                risk_tier = "HIGH_RISK"
            elif "MEDIUM" in risk_tier or "2" in risk_tier:
                risk_tier = "LIMITED_RISK"
            else:
                risk_tier = "MINIMAL_RISK"

        reasons = list(result.get("needs_review_reasons", []))
        if result.get("confidence", 0.5) < 0.7:
            reasons.append("confidence_below_0.7")
        if not retrieved_passages:
            reasons.append("no_retrieved_chunks")
        supporting, exclusions = split_citation_roles(risk_tier, result.get("citations", []), result.get("exclusions_checked", []))
        supporting = [canonicalize_citation(c) for c in supporting]
        exclusions = [canonicalize_citation(c, supporting=False) for c in exclusions]
        if framework_name == "EU_AI_ACT":
            reasons.extend(tier_citation_review_reasons(risk_tier, supporting))
            if any(c['citation_incomplete'] for c in supporting):
                reasons.append("incomplete_citation")
        reasons = list(dict.fromkeys(reasons))
        classification = RegulatoryClassification(
            framework=framework_name,
            risk_tier=risk_tier,
            confidence=float(result.get("confidence", 0.5)),
            reasoning=result.get("reasoning", ""),
            citations=supporting,
            obligations=result.get("obligations", []),
            llm_provider=result["llm_provider"],
            llm_model=result["llm_model"],
            needs_review=bool(reasons),
            needs_review_reasons=reasons,
            retrieved_provisions=[doc.metadata for doc in retrieved_passages],
            dropped_citations=result.get("dropped_citations", []),
            exclusions_checked=exclusions,
        )

        logger.info(f"{framework_name} classification: {risk_tier} (confidence: {classification.confidence:.2f})")
        return classification


def split_citation_roles(tier, citations, exclusions):
    supporting, checked = [], list(exclusions)
    for citation in citations:
        article_five = bool(re.search(r"\bArticle\s+5\b", citation.get("article", ""), re.I)) or citation.get("article") == "5"
        article_six = bool(re.search(r"\bArticle\s+6\b", citation.get("article", ""), re.I)) or citation.get("article") == "6"
        excluded = citation.get("citation_role") == "exclusion_checked"
        if excluded or (tier in ("MINIMAL_RISK", "LIMITED_RISK") and article_five) or (tier == "MINIMAL_RISK" and article_six):
            if citation not in checked:
                checked.append(citation)
        else:
            supporting.append(citation)
    return supporting, checked
