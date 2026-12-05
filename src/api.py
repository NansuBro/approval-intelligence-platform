"""FastAPI backend: safe, constrained natural-language questions over the approval data."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import ask
import policy_answer
from llm_client import LLMError
from query_engine import QuerySpec, load_tables, run_query

app = FastAPI(title="Approval Intelligence API",
              description="Questions over SYNTHETIC procurement approval data.")
TABLES = load_tables()


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


@app.get("/health")
def health():
    return {"status": "ok", "requests": len(TABLES["requests"]), "steps": len(TABLES["steps"])}


@app.post("/query")
def query(spec: QuerySpec):
    """Run a structured query directly (no LLM involved)."""
    try:
        return run_query(spec, TABLES)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/ask")
def ask_question(body: Question):
    try:
        spec = ask.question_to_spec(body.question, TABLES)
        result = run_query(spec, TABLES)
    except ask.CannotAnswer as e:
        raise HTTPException(422, f"Cannot answer this from the available data: {e}")
    except ValueError as e:  # includes JSON and validation errors
        raise HTTPException(400, f"The model produced an invalid query and it was rejected: {e}")
    except LLMError as e:
        raise HTTPException(502, str(e))

    try:
        answer = ask.phrase_answer(body.question, spec, result)
    except LLMError:
        answer = None  # the data result is still returned
    return {"question": body.question, "answer": answer,
            "query": spec.model_dump(), "result": result}


@app.post("/policy")
def policy(body: Question):
    """Answer a question about the DoA policy, using only retrieved clauses."""
    try:
        return {"question": body.question,
                **policy_answer.answer_policy_question(body.question)}
    except LLMError as e:
        raise HTTPException(502, str(e))