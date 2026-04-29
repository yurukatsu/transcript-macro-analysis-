"""Tests for the abstract BaseEventMetadataResolver default behaviour."""

from typing import Any

from transcript_macro_analysis.core.metadata import BaseEventMetadataResolver


class _StubResolver(BaseEventMetadataResolver):
    """Minimal resolver used to exercise default ABC methods."""

    def __init__(self, records: dict[str, dict[str, Any]]) -> None:
        self._records = records

    def resolve(self, event_id: str) -> dict[str, Any]:
        return {"event_id": event_id, **self._records[event_id]}

    def list_event_ids(self) -> list[str]:
        return sorted(self._records.keys())


def test_to_dataframe_default_uses_bulk_resolve() -> None:
    """Subclasses that don't override to_dataframe must still get a usable
    DataFrame built from the abstract bulk_resolve default."""
    resolver = _StubResolver(
        {
            "1001": {"company_name": "Acme"},
            "1002": {"company_name": "Beta"},
        }
    )
    df = resolver.to_dataframe()

    assert set(df.columns) == {"event_id", "company_name"}
    assert sorted(df["event_id"].tolist()) == ["1001", "1002"]
