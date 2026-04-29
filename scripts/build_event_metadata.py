"""Bootstrap script: build the event-metadata parquet from raw inputs.

Reads every headline under ``data/raw/headlines/`` and joins it with
``data/raw/security_code_list.csv`` on the primary RIC. Writes a single
parquet at ``data/processed/event_metadata.parquet`` that
:class:`ParquetEventMetadataResolver` can serve.

Re-run this whenever ``data/raw/`` changes. The output replaces the
previous parquet.
"""

from pathlib import Path
from typing import Any

import pandas as pd
from loguru import logger

from transcript_macro_analysis import JsonFileDataSource
from transcript_macro_analysis.core.types import HeadlineModel

DATA_RAW = Path("data/raw")
SECURITY_CODES_CSV = DATA_RAW / "security_code_list.csv"
OUT_PATH = Path("data/processed/event_metadata.parquet")

SECURITY_CODE_COLUMNS = {
    "RIC": "ric",
    "ISIN": "isin",
    "bbgticker": "bbgticker",
    "GICS_SECTOR": "gics_sector",
    "GICS_INDUSTRY_GROUP": "gics_industry_group",
    "GICS_INDUSTRY": "gics_industry",
    "GICS_SUB_INDUSTRY": "gics_sub_industry",
    "NAICS_CODE_LARGE": "naics_code_large",
    "COUNTRY_ISO": "country_iso",
}


def primary_ric(headline: HeadlineModel) -> str | None:
    """Return the first RIC symbol attached to the headline organisation.

    Args:
        headline: Parsed event headline.

    Returns:
        The first ``Symbol`` whose ``Type == 'RIC'``, or None when the
        headline carries no Symbols block.
    """
    org = getattr(headline, "Organization", None)
    if org is None:
        return None
    symbols = getattr(org, "Symbols", None)
    if symbols is None:
        return None
    for sym in getattr(symbols, "Symbol", []) or []:
        if getattr(sym, "Type", None) == "RIC":
            return getattr(sym, "Value", None)
    return None


def build_headlines_frame(source: JsonFileDataSource) -> pd.DataFrame:
    """Materialise the headline-derived columns of the metadata table.

    Args:
        source: Source of headline JSONs.

    Returns:
        DataFrame with one row per event (event_id, event_type, name,
        country_code, start_datetime, company_name, ric).
    """
    rows: list[dict[str, Any]] = []
    for event_id in source.list_event_ids():
        h = source.load_headline(event_id)
        rows.append(
            {
                "event_id": event_id,
                "event_type": h.EventType,
                "event_name": h.Name,
                "country_code": h.CountryCode,
                "start_datetime": h.Duration.StartDateTime,
                "company_name": h.Organization.Name,
                "ric": primary_ric(h),
            }
        )
    return pd.DataFrame(rows)


def load_security_codes(path: Path) -> pd.DataFrame:
    """Read the pipe-separated security code list and rename columns.

    Args:
        path: Path to ``security_code_list.csv``.

    Returns:
        DataFrame with the columns named in :data:`SECURITY_CODE_COLUMNS`,
        de-duplicated on ``ric``.
    """
    df = pd.read_csv(path, sep="|", dtype=str)
    df = df.rename(columns=SECURITY_CODE_COLUMNS)
    keep = list(SECURITY_CODE_COLUMNS.values())
    df = df[keep].drop_duplicates(subset=["ric"])
    return df


def main() -> None:
    """Build and write the event-metadata parquet.

    Returns:
        None. Side effect: writes :data:`OUT_PATH` and logs a coverage
        summary at INFO level.
    """
    source = JsonFileDataSource(DATA_RAW)
    headlines_df = build_headlines_frame(source)
    sec_df = load_security_codes(SECURITY_CODES_CSV)

    merged = headlines_df.merge(sec_df, on="ric", how="left")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    merged.to_parquet(OUT_PATH, index=False)

    n = len(merged)
    n_with_ric = int(merged["ric"].notna().sum())
    n_matched = int(merged["gics_sector"].notna().sum())
    logger.info("wrote rows={} path={}", n, OUT_PATH)
    logger.info("coverage with_ric={}/{}", n_with_ric, n)
    logger.info("coverage matched_in_security_code_list={}/{}", n_matched, n)


if __name__ == "__main__":
    main()
