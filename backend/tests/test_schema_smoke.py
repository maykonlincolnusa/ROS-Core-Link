from app.models.schemas import DecisionStatus, StructuredDecision


def test_structured_decision() -> None:
    item = StructuredDecision(status=DecisionStatus.NORMAL, confidence=0.8, reason="baseline")
    assert item.status == DecisionStatus.NORMAL
