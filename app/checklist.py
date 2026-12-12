from pydantic import BaseModel, ConfigDict


class RiderNeeds(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    has_luggage: bool
    needs_step_free_access: bool


def create_checklist(needs: RiderNeeds) -> list[str]:
    items = []
    if needs.has_luggage:
        items.append("Measure your suitcase against the RTA limits and plan to use the designated luggage area.")
    if needs.needs_step_free_access:
        items.extend([
            "Confirm step-free entrances, exits and transfers with RTA for the stations on your route.",
            "Ask RTA about lift availability shortly before departure.",
        ])
    return items
