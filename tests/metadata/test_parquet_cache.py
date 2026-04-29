from pathlib import Path

import pandas as pd
import pytest

from transcript_macro_analysis.metadata.parquet_cache import (
    ParquetEventMetadataResolver,
)


def _write_parquet(path: Path, rows: list[dict]) -> None:
    """Persist rows as a parquet file at ``path``."""
    pd.DataFrame(rows).to_parquet(path, index=False)


def _resolver_with(tmp_path: Path, rows: list[dict]) -> ParquetEventMetadataResolver:
    """Build a resolver pointing at a freshly written parquet."""
    path = tmp_path / "event_metadata.parquet"
    _write_parquet(path, rows)
    return ParquetEventMetadataResolver(path)


def test_resolve_returns_full_record(tmp_path: Path) -> None:
    resolver = _resolver_with(
        tmp_path,
        [
            {
                "event_id": "1001",
                "company_name": "Acme",
                "ric": "ACME.OQ",
                "gics_sector": "20",
            },
            {
                "event_id": "1002",
                "company_name": "Beta",
                "ric": "BETA.OQ",
                "gics_sector": "40",
            },
        ],
    )

    record = resolver.resolve("1001")
    assert record["company_name"] == "Acme"
    assert record["ric"] == "ACME.OQ"
    assert record["event_id"] == "1001"


def test_resolve_unknown_event_raises(tmp_path: Path) -> None:
    resolver = _resolver_with(tmp_path, [{"event_id": "1001", "company_name": "Acme"}])
    with pytest.raises(KeyError):
        resolver.resolve("9999")


def test_list_event_ids_returns_sorted_strings(tmp_path: Path) -> None:
    resolver = _resolver_with(
        tmp_path,
        [
            {"event_id": "1002", "company_name": "Beta"},
            {"event_id": "1001", "company_name": "Acme"},
        ],
    )
    assert resolver.list_event_ids() == ["1001", "1002"]


def test_event_id_coerced_to_string(tmp_path: Path) -> None:
    """Even when stored as int, event_id must be exposed as str for joins."""
    path = tmp_path / "event_metadata.parquet"
    pd.DataFrame([{"event_id": 1001, "company_name": "Acme"}]).to_parquet(
        path, index=False
    )
    resolver = ParquetEventMetadataResolver(path)

    assert resolver.list_event_ids() == ["1001"]
    assert resolver.resolve("1001")["company_name"] == "Acme"


def test_to_dataframe_returns_independent_copy(tmp_path: Path) -> None:
    """Mutating the returned DataFrame must not affect the cached one."""
    resolver = _resolver_with(tmp_path, [{"event_id": "1001", "company_name": "Acme"}])
    df = resolver.to_dataframe()
    df.loc[0, "company_name"] = "MUTATED"

    assert resolver.resolve("1001")["company_name"] == "Acme"


def test_bulk_resolve_default_returns_all(tmp_path: Path) -> None:
    resolver = _resolver_with(
        tmp_path,
        [
            {"event_id": "1001", "company_name": "Acme"},
            {"event_id": "1002", "company_name": "Beta"},
        ],
    )
    records = resolver.bulk_resolve()
    assert {r["company_name"] for r in records} == {"Acme", "Beta"}


def test_bulk_resolve_with_subset(tmp_path: Path) -> None:
    resolver = _resolver_with(
        tmp_path,
        [
            {"event_id": "1001", "company_name": "Acme"},
            {"event_id": "1002", "company_name": "Beta"},
        ],
    )
    records = resolver.bulk_resolve(["1002"])
    assert len(records) == 1
    assert records[0]["company_name"] == "Beta"


def test_missing_event_id_column_raises(tmp_path: Path) -> None:
    """A parquet without ``event_id`` cannot serve as a resolver source."""
    path = tmp_path / "bad.parquet"
    pd.DataFrame([{"company_name": "Acme"}]).to_parquet(path, index=False)
    resolver = ParquetEventMetadataResolver(path)
    with pytest.raises(ValueError, match="event_id"):
        resolver.list_event_ids()


def test_load_is_cached_across_calls(tmp_path: Path) -> None:
    """Subsequent calls must not re-read the parquet."""
    path = tmp_path / "event_metadata.parquet"
    pd.DataFrame([{"event_id": "1001", "company_name": "Acme"}]).to_parquet(
        path, index=False
    )
    resolver = ParquetEventMetadataResolver(path)
    resolver.list_event_ids()  # first read

    # Replace the file's contents; cache should ignore the change.
    pd.DataFrame([{"event_id": "9999", "company_name": "Different"}]).to_parquet(
        path, index=False
    )

    assert resolver.list_event_ids() == ["1001"]
