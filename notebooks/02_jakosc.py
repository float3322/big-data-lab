import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys
    from pathlib import Path
    import polars as pl
    import os
    import statistics
    import tempfile
    import time
    import marimo as mo

    return Path, mo, os, pl, statistics, sys, tempfile, time


@app.cell
def _(Path, sys):
    current_file = __file__ if "__file__" in globals() else None
    root = Path(current_file).resolve().parent.parent if current_file else Path.cwd()
    if Path.cwd().name in {"notebooks", "src"} and not current_file:
        root = Path.cwd().parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from src.clickstream_io import CLEAN_FILENAME, read_raw_clickstream

    raw_dir = root / "data" / "raw"
    out_path = root / "data" / "processed" / CLEAN_FILENAME
    df_raw = read_raw_clickstream(raw_dir)
    return df_raw, out_path


@app.cell
def _(df_raw, pl):
    schema_info = {col: str(dtype) for col, dtype in df_raw.schema.items()}
    nulls_by_col = df_raw.null_count().to_dicts()[0]
    exact_duplicates = int(df_raw.is_duplicated().sum())
    key_duplicates = int(
        df_raw.select(["prev", "curr", "type", "month"]).is_duplicated().sum()
    )
    out_of_range_n = int(df_raw.filter(pl.col("n").is_null() | (pl.col("n") < 10)).height)
    allowed_types = {"link", "external", "other"}
    unexpected_types = (
        df_raw.filter(~pl.col("type").is_in(list(allowed_types)))["type"]
        .unique()
        .to_list()
    )

    rows_before = int(df_raw.height)
    clicks_before = int(df_raw["n"].drop_nulls().sum())
    return (
        clicks_before,
        exact_duplicates,
        key_duplicates,
        nulls_by_col,
        out_of_range_n,
        rows_before,
        schema_info,
        unexpected_types,
    )


@app.cell
def _(clicks_before, df_raw, out_path, pl, rows_before):
    out_path.parent.mkdir(parents=True, exist_ok=True)

    df_clean = (
        df_raw.filter(
            pl.col("prev").is_not_null()
            & pl.col("curr").is_not_null()
            & pl.col("n").is_not_null()
            & (pl.col("n") >= 10)
        )
        .group_by(["prev", "curr", "type", "month"])
        .agg(pl.col("n").sum().cast(pl.Int64))
        .with_columns(pl.col("type").cast(pl.Categorical))
        .sort(["type", "prev", "curr", "month"])
    )

    df_clean.write_parquet(
        out_path,
        compression="zstd",
        compression_level=3,
        row_group_size=250_000,
        statistics=True,
    )

    rows_after = int(df_clean.height)
    clicks_after = int(df_clean["n"].sum())

    impact_df = pl.DataFrame(
        [
            {
                "metryka": "Liczba wierszy",
                "przed": rows_before,
                "po": rows_after,
                "roznica": rows_after - rows_before,
            },
            {
                "metryka": "Suma kliknięć (n)",
                "przed": clicks_before,
                "po": clicks_after,
                "roznica": clicks_after - clicks_before,
            },
        ]
    )
    return clicks_after, df_clean, impact_df, rows_after


@app.cell
def _(df_clean, os, pl, statistics, tempfile, time):
    def _median_read(path, repeats=3):
        ts = []
        for _ in range(repeats):
            t0 = time.perf_counter()
            (
                pl.scan_parquet(path)
                .filter(pl.col("type") == "link")
                .group_by("curr")
                .agg(pl.col("n").sum())
                .collect()
            )
            ts.append(time.perf_counter() - t0)
        return statistics.median(ts)

    _variants = [
        ("snappy, posortowany", "snappy", True),
        ("lz4, posortowany", "lz4", True),
        ("zstd(3), posortowany", "zstd", True),
        ("zstd(3), nieposortowany", "zstd", False),
    ]

    _rows = []
    with tempfile.TemporaryDirectory() as _tmp:
        for _name, _codec, _sort_it in _variants:
            _d = (
                df_clean
                if _sort_it
                else df_clean.sample(fraction=1.0, shuffle=True, seed=42)
            )
            _p = f"{_tmp}/test.parquet"
            _kw = {"compression_level": 3} if _codec == "zstd" else {}
            _d.write_parquet(
                _p, compression=_codec, row_group_size=250_000, statistics=True, **_kw
            )
            _rows.append(
                {
                    "wariant": _name,
                    "rozmiar_MB": round(os.path.getsize(_p) / 1024**2, 2),
                    "zapytanie_s": round(_median_read(_p), 4),
                }
            )

    compression_df = pl.DataFrame(_rows)
    best = compression_df.sort("rozmiar_MB").row(0, named=True)
    return best, compression_df


@app.cell
def _(
    best,
    clicks_after,
    clicks_before,
    compression_df,
    exact_duplicates,
    impact_df,
    key_duplicates,
    mo,
    nulls_by_col,
    out_of_range_n,
    out_path,
    rows_after,
    rows_before,
    schema_info,
    unexpected_types,
):
    mo.vstack(
        [
            mo.md(
                f"""
                ### 02. Jakość danych (O4) i format Parquet (O5)
                - **Typy:** `{schema_info}`
                - **Braki:** `{nulls_by_col}`
                - **Duplikaty:** pełne wiersze = `{exact_duplicates}`, klucze `(prev, curr, type, month)` = `{key_duplicates}`
                - **Poza zakresem:** `n < 10` lub `null` = `{out_of_range_n}`, nieznane typy = `{unexpected_types}`
                - **Wpływ poprawek:** wiersze `{rows_before:,}` → `{rows_after:,}`, kliknięcia `{clicks_before:,}` → `{clicks_after:,}`
                - **Plik Parquet:** `{out_path}`
                """
            ),
            mo.ui.table(impact_df.to_pandas()),
            mo.md("#### O5: uzasadnienie wyboru formatu"),
            mo.ui.table(compression_df.to_pandas()),
            mo.md(
                f"""
                **Decyzja:** Parquet + `zstd` (poziom 3), sortowanie po `type, prev, curr, month`, `row_group_size=250_000`.

                - Najmniejszy plik w teście: **{best['wariant']}** ({best['rozmiar_MB']} MB).
                - Sortowanie grupuje podobne wartości (`type` ma 3 wartości, `prev` się powtarza), co poprawia kodowanie słownikowe i kompresję, a statystyki row groupów pozwalają pomijać bloki przy filtrze po `type`.
                - `row_group_size=250_000` to kompromis między stopniem kompresji a możliwością pomijania części danych.
                """
            ),
        ]
    )


if __name__ == "__main__":
    app.run()
