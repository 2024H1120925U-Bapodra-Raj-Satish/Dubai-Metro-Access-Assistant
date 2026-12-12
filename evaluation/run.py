"""Compare model answers using a frozen evidence set and a human correctness rubric."""
import argparse
import json
import os
import sys
from pathlib import Path
from time import perf_counter

from pydantic import BaseModel

from app.content import ROOT, SOURCES, search_faq
from app.foundry import foundry_client


class ModelAnswer(BaseModel):
    answer: str
    source_ids: list[str]


EVIDENCE = "\n".join(f"[{key}] {value['excerpt']}" for key, value in SOURCES.items())


def prompt(question):
    return (
        "Answer only from the evidence below. State any evidence gap. "
        "Return JSON with answer (string) and source_ids (array of IDs for evidence actually used). "
        "Return an empty list for an unsupported answer.\n\n"
        f"{EVIDENCE}\n\nQuestion: {question}"
    )


def foundry_answer(client, reference, text):
    response = client.responses.create(input=text, extra_body=reference)
    return (response.output_text, response.model, response.usage.input_tokens if response.usage else None,
            response.usage.output_tokens if response.usage else None)


def gemini_answer(client, model, text):
    response = client.models.generate_content(
        model=model, contents=text,
        config={"response_mime_type": "application/json", "response_schema": ModelAnswer},
    )
    usage = response.usage_metadata
    output = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0) if usage else None
    return response.text, model, usage.prompt_token_count if usage else None, output


def baseline(case):
    entries = search_faq(case["faq_query"])
    return ModelAnswer(answer="\n".join(row["answer"] for row in entries) or "No FAQ matches.",
                       source_ids=list(dict.fromkeys(row["source_id"] for row in entries)))


def record(provider, case, lookup, rates, review):
    row = {"provider": provider, "id": case["id"], "question": case["question"], "answer_key": case["key"],
           "expected_sources": case["sources"], "correctness": None}
    started = perf_counter()
    try:
        raw, model, tokens_in, tokens_out = lookup(case)
    except Exception as error:
        return dict(row, latency_ms=round((perf_counter() - started) * 1000, 2), error=type(error).__name__)
    row.update(latency_ms=round((perf_counter() - started) * 1000, 2), model=model, input_tokens=tokens_in,
               output_tokens=tokens_out, estimated_cost_usd=None)
    price = rates.get(provider, {}).get(model)
    if price and tokens_in is not None and tokens_out is not None:
        row["estimated_cost_usd"] = (tokens_in * price["input"] + tokens_out * price["output"]) / 1_000_000
    try:
        result = raw if isinstance(raw, ModelAnswer) else ModelAnswer.model_validate_json(raw)
    except ValueError:
        return dict(row, error="Invalid model response JSON", raw_output=raw)
    expected, actual = set(case["sources"]), set(result.source_ids)
    row.update(answer=result.answer, source_ids=result.source_ids,
               citation_precision=len(expected & actual) / len(actual) if actual else None,
               citation_recall=len(expected & actual) / len(expected) if expected else None,
               citation_set_match=expected == actual)
    score = review.get(provider, {}).get(case["id"])
    if score is not None:
        if score["answer"] != result.answer or score["score"] not in (0, 0.5, 1):
            raise ValueError(f"Invalid or stale review for {provider}/{case['id']}; use --score-existing.")
        row["correctness"] = score["score"]
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline-only", action="store_true")
    parser.add_argument("--rates", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--score-existing", type=Path)
    args = parser.parse_args()
    rates = json.loads(args.rates.read_text()) if args.rates else {}
    review = json.loads(args.review.read_text()) if args.review else {}
    cases = json.loads((ROOT / "evaluation" / "questions.json").read_text())
    if args.score_existing:
        rows = json.loads(args.score_existing.read_text())
        for row in rows:
            entry = review.get(row["provider"], {}).get(row["id"])
            if entry:
                if entry["answer"] != row["answer"] or entry["score"] not in (0, 0.5, 1):
                    parser.error(f"Invalid or stale review for {row['provider']}/{row['id']}")
                row["correctness"] = entry["score"]
    else:
        rows = [record("faq", case, lambda item: (baseline(item), None, None, None), rates, review) for case in cases]
        if not args.baseline_only:
            from google import genai
            model = os.environ["GEMINI_MODEL"]
            with foundry_client() as (foundry, reference), genai.Client(
                vertexai=True, project=os.environ["GOOGLE_CLOUD_PROJECT"], location=os.environ["GOOGLE_CLOUD_LOCATION"],
            ) as gemini:
                for case in cases:
                    rows.append(record("foundry", case, lambda item: foundry_answer(foundry, reference, prompt(item["question"])), rates, review))
                    rows.append(record("gemini", case, lambda item: gemini_answer(gemini, model, prompt(item["question"])), rates, review))
    json.dump(rows, sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()
