import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name: str):
    return json.loads((ROOT / "shared" / name).read_text(encoding="utf-8"))


SOURCES = {item["id"]: item for item in load("sources.json")}
FAQ = load("faq.json")


def search_faq(query: str):
    terms = query.casefold().split()
    return [
        item for item in FAQ
        if all(term in " ".join(item[k] for k in ("question", "answer", "category")).casefold() for term in terms)
    ]
