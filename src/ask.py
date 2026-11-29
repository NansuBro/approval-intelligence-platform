"""Question -> validated query spec -> (after execution) plain-English answer."""
import json
import re

from llm_client import chat
from query_engine import QuerySpec, describe_menu

SYSTEM = """You translate a procurement analyst's question into ONE JSON query spec.
Reply with JSON only, no prose.

Shape: {"metric": str, "group_by": str or null, "filters": [{"field": str, "op": "eq"|"gte"|"lte"|"contains", "value": str or number}], "sort": "asc"|"desc", "limit": number from 1 to 20}

Rules:
- Use ONLY the metrics, group_by fields and filter fields listed below. Never invent names.
- Always include "sort" (default "desc") and "limit" (default 10). Use null for group_by when no breakdown is asked.
- For "which approver is slowest / delays the most" use metric peer_wait_ratio grouped by approver_id. It compares approvers fairly within their level.
- For "which one / who is top / highest" use limit 1.
- If the question cannot be answered with this menu, reply {"error": "short reason"}.

__MENU__"""


class CannotAnswer(Exception):
    pass


def _json_text(text):
    return re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()


def question_to_spec(question, tables):
    raw = chat([{"role": "system", "content": SYSTEM.replace("__MENU__", describe_menu(tables))},
                {"role": "user", "content": question}], json_mode=True)
    data = json.loads(_json_text(raw))
    if isinstance(data, dict) and "error" in data:
        raise CannotAnswer(str(data["error"]))
    return QuerySpec.model_validate(data)


def phrase_answer(question, spec, result):
    system = ("You are a procurement analytics assistant. Answer the question in 1 to 3 sentences "
              "using ONLY the numbers in RESULT. Do not add facts, causes or speculation. "
              "Mention units (days, hours, USD, ratio). If rows is empty, say no matching data. "
              "The data is synthetic.")
    user = f"QUESTION: {question}\nQUERY: {spec.model_dump_json()}\nRESULT: {json.dumps(result)}"
    return chat([{"role": "system", "content": system}, {"role": "user", "content": user}]).strip()