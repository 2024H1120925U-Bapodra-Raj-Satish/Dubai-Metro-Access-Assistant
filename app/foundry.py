import json
import os
from contextlib import contextmanager

from pydantic import ValidationError

from .checklist import RiderNeeds, create_checklist
from .content import SOURCES
from .guidance import GAP, citation
from .schemas import ChatResponse


@contextmanager
def foundry_client():
    from azure.ai.projects import AIProjectClient
    from azure.identity import ClientSecretCredential

    with ClientSecretCredential(
        os.environ["AZURE_TENANT_ID"],
        os.environ["AZURE_CLIENT_ID"],
        os.environ["AZURE_CLIENT_SECRET"],
    ) as credential:
        with AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=credential) as project:
            with project.get_openai_client(timeout=35, max_retries=1) as client:
                yield client, {"agent_reference": {"name": os.environ["FOUNDRY_AGENT_NAME"], "type": "agent_reference"}}


def grounded_response(response, checklist):
    answer = []
    ids = []
    by_url = {source["url"]: key for key, source in SOURCES.items()}
    blob_base = os.environ.get("RTA_BLOB_BASE_URL", "").rstrip("/")
    if blob_base:
        by_url.update({f"{blob_base}/{key}.md": key for key in SOURCES})
    by_filename = {f"{key}.md": key for key in SOURCES}
    gap = False
    for item in response.output:
        if item.type != "message":
            continue
        for content in item.content:
            if content.type != "output_text":
                continue
            annotations = content.annotations
            matched = []
            for annotation in annotations:
                url = getattr(annotation, "url", None)
                filename = getattr(annotation, "filename", None)
                key = by_url.get(url) or by_filename.get(filename)
                if key:
                    matched.append(key)
            if matched and len(matched) == len(annotations):
                answer.append(content.text)
                ids.extend(matched)
            else:
                gap = True
    if gap or not answer:
        answer.append(GAP)
    return ChatResponse(answer="\n\n".join(answer), citations=[citation(key) for key in dict.fromkeys(ids)], checklist=checklist)


def run_agent(client, reference, question: str) -> ChatResponse:
    response = client.responses.create(input=question, extra_body=reference)
    checklist: list[str] = []
    for _ in range(4):
        outputs = []
        for item in response.output:
            if item.type != "function_call":
                continue
            result = {"error": "Unknown tool"}
            if item.name == "create_checklist":
                try:
                    needs = RiderNeeds.model_validate_json(item.arguments)
                except ValidationError:
                    result = {"error": "Supply both boolean rider needs."}
                else:
                    new_items = create_checklist(needs)
                    checklist = list(dict.fromkeys(checklist + new_items))
                    result = {"checklist": new_items}
            outputs.append({"type": "function_call_output", "call_id": item.call_id, "output": json.dumps(result)})
        if not outputs:
            if response.status != "completed":
                raise RuntimeError("Foundry response incomplete")
            return grounded_response(response, checklist)
        response = client.responses.create(input=outputs, previous_response_id=response.id, extra_body=reference)
    raise RuntimeError("Foundry exceeded the checklist tool call limit")


def live_answer(question: str) -> ChatResponse:
    with foundry_client() as (client, reference):
        return run_agent(client, reference, question)
