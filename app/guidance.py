import re

from .checklist import RiderNeeds, create_checklist
from .content import SOURCES
from .schemas import ChatResponse, Citation

LIFT = r"\b(lifts?|elevators?)\b"
LIVE = r"\b(now|today|tomorrow|currently|working|operational|broken|out of (service|order)|in service|outages?|status|open|closed|available|running)\b"
GAP = "The available RTA sources do not confirm that detail. For Metro questions, call RTA at 800 9090 in the UAE."


def citation(source_id: str) -> Citation:
    source = SOURCES[source_id]
    return Citation(title=source["title"], url=source["url"])


def lift_status(question: str) -> ChatResponse | None:
    # General availability questions can use the facilities guide.
    general = re.search(r"\b(all|every|each)\b.*\bstations?\b", question, re.I)
    check = re.sub(r"\bavailable\b", "", question, flags=re.I) if general else question
    if re.search(LIFT, question, re.I) and re.search(LIVE, check, re.I):
        return ChatResponse(
            answer="I can’t verify live lift status. Contact RTA at 800 9090 with the station name and ask them to confirm the lift and step-free route before you leave.",
            citations=[citation("contact")],
        )
    return None


def mock_answer(question: str) -> ChatResponse:
    luggage = bool(re.search(r"\b(luggage|suitcases?|bags?|baggage)\b", question, re.I))
    access = bool(re.search(r"\b(wheelchairs?|step[- ]free|accessible|accessibility|lifts?|elevators?)\b", question, re.I))
    fares = bool(re.search(r"\b(nol|fares?|zones?|cost|transfers?|tickets?)\b", question, re.I))
    topics = [key for key, matches in (("luggage", luggage), ("access", access), ("fares", fares)) if matches]
    followup = " Confirm exact station entrances, transfers and lift availability with RTA." if access else ""
    return ChatResponse(
        answer="Mock response · " + (" ".join(SOURCES[key]["excerpt"] for key in topics) + followup if topics else GAP),
        citations=[citation(key) for key in topics + (["contact"] if access else [])],
        checklist=create_checklist(RiderNeeds(has_luggage=luggage, needs_step_free_access=access)),
    )
