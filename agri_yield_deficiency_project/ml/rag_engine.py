import re
from backend.database import get_connection


def _tokenize(text: str):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def retrieve_rag_advice(query: str, crop: str = "", deficiency_class: str = "", top_k: int = 2):
    """
    Paper 2 RAG Retriever over the SQLite agricultural knowledge base.
    Scores entries by token overlap with query, crop, and diagnosed deficiency.
    """
    if "ripening" in deficiency_class.lower():
        return {
            "answer": (
                f"**Normal Ripening (Harvest Stage — {crop})**: Uniform golden-yellowing at maturity is natural crop ripening, "
                "NOT Nitrogen deficiency. **Recommended Action**: Do not apply Urea or extra Nitrogen now (it can delay maturity and hurt grain quality). "
                "Prepare for harvesting."
            ),
            "sources": [],
        }
    conn = get_connection()
    rows = conn.execute("SELECT * FROM rag_knowledge_base").fetchall()
    conn.close()

    q_tokens = _tokenize(f"{query} {crop} {deficiency_class}")
    scored = []
    for r in rows:
        doc_text = f"{r['topic']} {r['crop']} {r['nutrient']} {r['symptoms']} {r['remedy']} {r['subsidy_scheme']}"
        d_tokens = _tokenize(doc_text)
        overlap = len(q_tokens & d_tokens)
        if deficiency_class and deficiency_class.lower().split()[0] in r["topic"].lower():
            overlap += 5
        scored.append((overlap, dict(r)))

    scored.sort(key=lambda x: x[0], reverse=True)
    results = [item for _, item in scored[:top_k]]

    if not results:
        return {
            "answer": "Run a Soil Health Card test and maintain balanced NPK with pH 6.0-7.0.",
            "sources": [],
        }

    primary = results[0]
    answer = (
        f"**{primary['topic']} ({primary['nutrient']})**: {primary['symptoms']} "
        f"**Recommended Remedy**: {primary['remedy']} "
        f"**Eligible Subsidy / Scheme**: {primary['subsidy_scheme']}"
    )
    return {
        "answer": answer,
        "sources": results,
    }
