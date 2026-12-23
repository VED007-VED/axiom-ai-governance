"""SQL-backed governance answers, classification explainers, and grounded EU AI Act Q&A."""
import json
import re

from fastapi import APIRouter, Depends
from langchain.schema import Document
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_current_user, get_session
from argus.config import settings
from argus.core.llm import get_llm
from argus.core.llm_schemas import AnswerOutput
from argus.core.registry.models import AISystem, GovernanceAlert
from argus.core.schemas import QARequest, QAResponse
from argus.rag.retriever import RegulatoryRetriever

router = APIRouter()
DECLINE = "I can only answer questions about the AI system registry, its governance alerts, and the indexed EU AI Act."
NOT_FOUND = "not found in the indexed text"

IGNORED_SYSTEM_TOKENS = {
    "system", "systems", "model", "engine", "filter", "ai", "v2", "v1", "v3", "the", "a", "an",
    "what", "is", "why", "who", "owns", "tier", "risk", "of", "for", "and", "does", "have",
    "open", "alerts", "alert", "which", "jurisdictions", "apply", "to", "explain", "how",
}


def value(item):
    return getattr(item, "value", item)


def system_row(system):
    return {
        "table": "ai_systems",
        "id": str(system.id),
        "system_id": system.system_id,
        "name": system.name,
        "risk_tier": value(system.risk_tier),
        "owner_team": system.owner_team,
        "owner_email": system.owner_email,
        "jurisdictions": system.jurisdictions,
    }


def sql_answer(answer, rows, query_type="registry_query"):
    sources = [f"{r['table']}:{r['id']} - {r['name']} ({r['system_id']})" for r in rows]
    return QAResponse(
        answer=answer,
        sources=sources,
        row_sources=rows,
        query_type=query_type,
        needs_review=False,
    )


def matching_systems(question, systems):
    q_lower = question.lower()
    words = set(re.findall(r"[a-z0-9]+", q_lower)) - IGNORED_SYSTEM_TOKENS
    exact_matches = []
    scored = []
    for system in systems:
        if system.system_id.lower() in q_lower or system.name.lower() in q_lower:
            exact_matches.append(system)
            continue
        identity = set(re.findall(r"[a-z0-9]+", system.name.lower())) - IGNORED_SYSTEM_TOKENS
        if identity and identity <= words:
            exact_matches.append(system)
            continue
        overlap = len(identity & words)
        if overlap >= 2 or (overlap == 1 and any(len(tok) >= 6 for tok in (identity & words))):
            scored.append((overlap, system))
    if exact_matches:
        return exact_matches
    if scored:
        best = max(score for score, _ in scored)
        return [sys_obj for score, sys_obj in scored if score == best]
    return []


def citation_chunks(frameworks):
    """Ground an explanation in the stored classification's citation identities."""
    chunks = []
    for data in frameworks.values():
        for citation in data.get("citations", []):
            label = citation.get("canonical_citation") or citation.get("article", "")
            article = re.search(r"(?:Article\s+)?(\d+)", citation.get("article", ""), re.I)
            annex = citation.get("annex") or (re.search(r"Annex\s+([IVXLCDM]+)", label, re.I) or [None, None])[1]
            if annex:
                point = re.search(r"(\d+)(?:\(([a-z])\))?", citation.get("point") or "")
                metadata = {
                    "section_type": "annex",
                    "annex_id": annex,
                    "annex_point": point[1] if point else "",
                    "annex_subpoint": point[2] if point else "",
                }
            else:
                metadata = {"section_type": "article", "article_number": int(article[1]) if article else None}
            chunks.append(Document(page_content=label + "\n" + (citation.get("excerpt") or ""), metadata=metadata))
    return chunks


def _clean_regulatory_text(text: str) -> str:
    cleaned = re.sub(r"OJ\s+L,\s*[^\n]+", "", text)
    cleaned = re.sub(r"ELI:\s*http\S+", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _chunk_to_citation(doc: Document) -> dict:
    meta = doc.metadata or {}
    label = meta.get("citation") or meta.get("article") or "EU AI Act"
    title = meta.get("title") or meta.get("article_title") or meta.get("annex_title") or ""
    page = meta.get("page_number")
    body = doc.page_content.split("\n", 1)[-1]
    clean_body = _clean_regulatory_text(body)
    excerpt = (clean_body[:260].rsplit(" ", 1)[0] + "...") if len(clean_body) > 260 else clean_body
    return {
        "article": label,
        "canonical_citation": label,
        "title": title,
        "excerpt": excerpt,
        "page_number": page,
    }


def _extractive_regulation_answer(question: str, chunks: list[Document]) -> dict:
    """Synthesize a clean, readable extractive answer directly from indexed EU AI Act chunks."""
    bullets = []
    citations = []
    seen_labels = set()
    for doc in chunks[:4]:
        cite = _chunk_to_citation(doc)
        label = cite["canonical_citation"]
        if label not in seen_labels:
            citations.append(cite)
            seen_labels.add(label)
        page_note = f" (p. {cite['page_number']})" if cite.get("page_number") else ""
        title_note = f" — {cite['title']}" if cite.get("title") else ""
        bullets.append(f"- **{label}{title_note}**{page_note}: {cite['excerpt']}")
    header = "Extractive grounded summary from indexed EU AI Act (Regulation 2024/1689) passages (no external LLM configured):"
    return {
        "answer": header + "\n\n" + "\n\n".join(bullets),
        "citations": citations,
    }


async def explain_system(question, system):
    frameworks = {
        key: data
        for key, data in (system.regulatory_citations or {}).items()
        if data.get("status") == "assessed" or data.get("risk_tier")
    }
    context = {
        **system_row(system),
        "classification_reasoning": system.risk_classification_reasoning,
        "frameworks": frameworks,
    }
    original = "; ".join(
        f"{key}: {data.get('risk_tier')}, produced by {data.get('llm_provider', 'not recorded')} / {data.get('llm_model') or 'not recorded'}"
        for key, data in frameworks.items()
    ) or "Original provider/model not recorded"
    prefix = f"Stored tier: {value(system.risk_tier)}. Original classification: {original}. "
    stored_citations = [
        c
        for data in frameworks.values()
        for c in (data.get("citations") or [])
    ]
    fallback = {
        "answer": " ".join(data.get("reasoning", "") for data in frameworks.values())
        or system.risk_classification_reasoning
        or "No stored reasoning available.",
        "citations": stored_citations,
    }
    prompt = (
        "Explain the stored tier using only this registry classification context. Do not reclassify, "
        "invent reasons, or assert that a framework without an assessment was assessed. "
        "State the provider and model that produced the original tier.\n"
        + json.dumps(context, default=str)
        + "\nQuestion: "
        + question
    )
    result = await get_llm(settings).generate_json(
        prompt, AnswerOutput, fallback,
        chunks=citation_chunks(frameworks), max_tokens=650, max_attempts=1,
    )
    reasons = list(result.get("needs_review_reasons", []))
    for data in frameworks.values():
        reasons.extend(data.get("needs_review_reasons", []))
    return QAResponse(
        answer=prefix + result["answer"],
        sources=[f"ai_systems:{system.id} - {system.name} ({system.system_id})"],
        row_sources=[system_row(system)],
        stored_classification=context,
        citations=result.get("citations", []),
        llm_provider=result["llm_provider"],
        llm_model=result["llm_model"],
        needs_review=result.get("needs_review", False) or any(d.get("needs_review", False) for d in frameworks.values()),
        needs_review_reasons=list(dict.fromkeys(reasons)),
        query_type="registry_query",
    )


async def regulation_answer(question):
    requested_art = re.search(r"\barticle\s+(\d+)\b", question, re.I)
    requested_annex = re.search(r"\bannex\s+([IVXLCDM]+)\b", question, re.I)
    requested_point = re.search(r"\bpoint\s+(\d+)(?:\(([a-z])\))?", question, re.I)

    search_filter = None
    if requested_art:
        search_filter = {"section_type": "article", "article_number": int(requested_art[1])}
    elif requested_annex:
        search_filter = {"section_type": "annex", "annex_id": requested_annex[1].upper()}
        if requested_point:
            search_filter["annex_point"] = requested_point[1]
            if requested_point[2]:
                search_filter["annex_subpoint"] = requested_point[2].lower()

    retriever = RegulatoryRetriever(settings.database_url)
    try:
        chunks = retriever.retrieve("EU_AI_ACT", question, k=5, filter=search_filter)
        if not chunks and requested_annex and requested_point:
            # Relax point/subpoint filter to Annex-level if exact subpoint metadata wasn't tagged
            chunks = retriever.retrieve(
                "EU_AI_ACT", question, k=5,
                filter={"section_type": "annex", "annex_id": requested_annex[1].upper()},
            )
    finally:
        retriever.engine.dispose()

    if requested_art:
        chunks = [doc for doc in chunks if str(doc.metadata.get("article_number")) == requested_art[1]]
    if not chunks:
        return QAResponse(
            answer=NOT_FOUND,
            sources=[],
            citations=[],
            query_type="compliance_query",
            status="not_found",
            needs_review=True,
            needs_review_reasons=["no_retrieved_chunks"],
        )

    prompt = (
        "Answer only from the retrieved EU AI Act text below. Cite the provision. "
        "Do not use regulatory facts from memory. If the text does not establish the requested fact, "
        f"say '{NOT_FOUND}'.\nQuestion: {question}"
    )
    fallback = _extractive_regulation_answer(question, chunks)
    result = await get_llm(settings).generate_json(
        prompt, AnswerOutput, fallback,
        chunks=chunks, max_tokens=700, max_attempts=1,
    )
    sources = list(dict.fromkeys(
        f"{d.metadata.get('citation', d.metadata.get('article', 'EU AI Act'))} - "
        f"{d.metadata.get('source', 'indexed text')}, p. {d.metadata.get('page_number', 'not recorded')}"
        for d in chunks
    ))
    citations = result.get("citations") or []
    reasons = list(result.get("needs_review_reasons", []))
    if not citations:
        reasons.append("missing_citation")
    return QAResponse(
        answer=result["answer"],
        citations=citations,
        sources=sources,
        llm_provider=result["llm_provider"],
        llm_model=result["llm_model"],
        needs_review=bool(reasons) or result.get("needs_review", False),
        needs_review_reasons=list(dict.fromkeys(reasons)),
        query_type="compliance_query",
    )


@router.post("/ask", response_model=QAResponse)
async def answer_question(
    request: QARequest,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    question = request.question.strip()
    lower = question.lower().replace("-", " ")

    # Route legal / EU AI Act questions (Articles, Annexes, obligations, prohibitions, transparency) to RAG
    is_legal_query = bool(re.search(
        r"\b(article\s+\d+|annex\s+[ivxlcdm]+|eu\s+ai\s+act|prohibit(?:ed|ions?)?|obligations?|human\s+oversight|transparency|conformity\s+assessment|recitals?)\b",
        question,
        re.I,
    ))
    is_registry_topic = bool(re.search(
        r"\b(system|systems|registered|registry|alerts?|tier|risk|owns?|owners?|jurisdictions?)\b",
        lower,
    ))

    if is_legal_query and not ("why" in lower and is_registry_topic):
        return await regulation_answer(question)

    if not is_registry_topic:
        return QAResponse(answer=DECLINE, sources=[], query_type="out_of_scope", status="declined", needs_review=False)
    if not re.search(r"\b(how many|which|list|show|who|what|why|explain)\b", lower):
        return QAResponse(answer=DECLINE, sources=[], query_type="out_of_scope", status="declined", needs_review=False)

    systems = (await session.execute(select(AISystem).where(AISystem.is_active).order_by(AISystem.system_id))).scalars().all()
    matches = matching_systems(question, systems)

    if "why" in lower or "explain" in lower:
        if len(matches) != 1:
            return sql_answer(
                "Specify one registered system to explain its stored classification.",
                [system_row(s) for s in matches],
            )
        return await explain_system(question, matches[0])

    if "alert" in lower:
        chosen = matches or systems
        statement = select(GovernanceAlert).where(
            GovernanceAlert.resolved.is_(False),
            GovernanceAlert.system_id.in_([s.id for s in chosen]),
        )
        if "critical" in lower:
            statement = statement.where(GovernanceAlert.severity == "CRITICAL")
        alerts = (await session.execute(statement.order_by(GovernanceAlert.id))).scalars().all()
        by_id = {s.id: s for s in chosen}
        rows = [
            {
                "table": "governance_alerts",
                "id": str(a.id),
                "system_id": by_id[a.system_id].system_id,
                "name": by_id[a.system_id].name,
                "severity": value(a.severity),
                "resolved": a.resolved,
                "title": a.title,
            }
            for a in alerts
        ]
        if "how many" in lower:
            label = ", ".join(f"{s.name} ({s.system_id})" for s in chosen)
            return sql_answer(
                f"{label}: {len(alerts)} open{' critical' if 'critical' in lower else ''} alerts.",
                rows + [system_row(s) for s in chosen],
                "alert_query",
            )
        affected = [s for s in chosen if any(a.system_id == s.id for a in alerts)]
        return sql_answer(
            "Systems with unresolved"
            + (" critical" if "critical" in lower else "")
            + " alerts: "
            + (", ".join(f"{s.name} ({s.system_id})" for s in affected) or "none")
            + ".",
            rows,
            "alert_query",
        )

    chosen = matches or systems
    tiers = {
        "high risk": "HIGH_RISK",
        "minimal risk": "MINIMAL_RISK",
        "limited risk": "LIMITED_RISK",
        "prohibited": "PROHIBITED",
    }
    for phrase, tier in tiers.items():
        if phrase in lower:
            chosen = [s for s in chosen if value(s.risk_tier) == tier]
    if "jurisdiction" in lower:
        requested = re.search(r"\b(EU|IN|UK|US)\b", question)
        if requested:
            chosen = [s for s in chosen if requested[1] in s.jurisdictions]

    rows = [system_row(s) for s in chosen]
    if "how many" in lower:
        answer = f"{len(chosen)} active AI systems are registered matching this query."
    elif re.search(r"\b(owns?|owners?)\b", lower):
        answer = "; ".join(
            f"{s.name} ({s.system_id}): owner team {s.owner_team}; owner email {s.owner_email or 'not recorded'}"
            for s in chosen
        ) or "No matching systems."
    else:
        answer = "; ".join(
            f"{s.name} ({s.system_id}): {value(s.risk_tier)}; jurisdictions {', '.join(s.jurisdictions)}"
            for s in chosen
        ) or "No matching systems."
    return sql_answer(answer, rows)
