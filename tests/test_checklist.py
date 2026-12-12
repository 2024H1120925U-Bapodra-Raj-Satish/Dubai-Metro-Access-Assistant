import pytest
from pydantic import ValidationError

from app.checklist import RiderNeeds, create_checklist


@pytest.mark.parametrize(("luggage", "step_free", "count"), [
    (True, False, 1), (False, True, 2), (True, True, 3), (False, False, 0),
])
def test_checklist(luggage, step_free, count):
    items = create_checklist(RiderNeeds(has_luggage=luggage, needs_step_free_access=step_free))
    assert len(items) == count
    assert any("suitcase" in item for item in items) == luggage
    assert any("step-free" in item for item in items) == step_free


def test_arguments_require_booleans():
    with pytest.raises(ValidationError):
        RiderNeeds(has_luggage="true", needs_step_free_access=False)
