from pathlib import Path

import polars as pl

MONTHS = [f"2026-{m:02d}" for m in range(3, 11)]  # używane tylko w download.py / 03_analiza.py
CLEAN_FILENAME = "clickstream_plwiki_clean.parquet"
RAW_PATTERN = "clickstream-plwiki-*.tsv"
SCHEMA = {"prev": pl.String, "curr": pl.String, "type": pl.String, "n": pl.Int64}


def raw_filename(month: str) -> str:
    return f"clickstream-plwiki-{month}.tsv"


def get_project_root(file_path: str | None = None) -> Path:
    if file_path:
        p = Path(file_path).resolve()
        if p.parent.name in {"notebooks", "src"}:
            return p.parent.parent
    cwd = Path.cwd().resolve()
    if cwd.name in {"notebooks", "src"}:
        return cwd.parent
    return cwd


def raw_files(raw_dir: Path) -> list[Path]:
    """Wszystkie surowe pliki TSV w katalogu, posortowane po nazwie (miesiącu)."""
    files = sorted(raw_dir.glob(RAW_PATTERN))
    if not files:
        raise FileNotFoundError(f"Brak plików {RAW_PATTERN} w {raw_dir}")
    return files


def scan_raw_clickstream(raw_dir: Path) -> pl.LazyFrame:
    """Scala wszystkie pliki w jeden LazyFrame z dodatkową kolumną month."""
    frames = []
    for path in raw_files(raw_dir):
        month = path.stem.removeprefix("clickstream-plwiki-")
        frames.append(
            pl.scan_csv(
                path,
                separator="\t",
                has_header=False,
                schema=SCHEMA,
                quote_char=None,
                null_values=[""],
            ).with_columns(pl.lit(month).alias("month"))
        )
    return pl.concat(frames)


def read_raw_clickstream(raw_dir: Path) -> pl.DataFrame:
    return scan_raw_clickstream(raw_dir).collect()