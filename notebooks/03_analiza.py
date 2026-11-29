import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import statistics
    import sys
    import time
    import duckdb
    import csv
    import pandas as pd
    import polars as pl
    import altair as alt
    import marimo as mo
    from pathlib import Path

    return Path, alt, csv, duckdb, mo, pd, pl, statistics, sys, time


@app.cell
def _(Path, duckdb, sys):
    current_file = __file__ if "__file__" in globals() else None
    root = Path(current_file).resolve().parent.parent if current_file else Path.cwd()
    if Path.cwd().name in {"notebooks", "src"} and not current_file:
        root = Path.cwd().parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from src.clickstream_io import (
        CLEAN_FILENAME,
        raw_files,
        read_raw_clickstream,
        scan_raw_clickstream,
    )

    raw_dir = root / "data" / "raw"
    pq_path = root / "data" / "processed" / CLEAN_FILENAME

    tsv_mb = sum(p.stat().st_size for p in raw_files(raw_dir)) / (1024 * 1024)
    pq_mb = pq_path.stat().st_size / (1024 * 1024)
    con = duckdb.connect()
    return (
        con,
        pq_mb,
        pq_path,
        raw_dir,
        raw_files,
        read_raw_clickstream,
        scan_raw_clickstream,
        tsv_mb,
    )


@app.cell
def _(
    con,
    csv,
    pd,
    pl,
    pq_mb,
    pq_path,
    raw_dir,
    raw_files,
    read_raw_clickstream,
    scan_raw_clickstream,
    statistics,
    time,
    tsv_mb,
):
    # O7 + benchmark narzędzi: to samo zapytanie w pandas / Polars / DuckDB.
    # Zapytanie: top 10 artykułów docelowych dla type='link' i n>=10.
    # Każda funkcja zwraca (nazwa_top1, kliknięcia_top1) do kontroli zgodności wyników.
    def _bench(fn, repeats=3):
        fn()  # rozgrzewka (cache dyskowy)
        ts = []
        res = None
        for _ in range(repeats):
            t0 = time.perf_counter()
            res = fn()
            ts.append(time.perf_counter() - t0)
        return statistics.median(ts), res

    def _pl_query(lf):
        out = (
            lf.filter((pl.col("type") == "link") & (pl.col("n") >= 10))
            .group_by("curr")
            .agg(pl.col("n").sum())
            .sort("n", descending=True)
            .head(10)
            .collect()
        )
        return out["curr"][0], int(out["n"][0])

    def _polars_tsv_eager():
        return _pl_query(read_raw_clickstream(raw_dir).lazy())

    def _polars_tsv_lazy():
        return _pl_query(scan_raw_clickstream(raw_dir))

    def _polars_pq_eager():
        return _pl_query(pl.read_parquet(pq_path).lazy())

    def _polars_pq_lazy():
        return _pl_query(pl.scan_parquet(pq_path))

    def _duckdb_pq():
        out = con.sql(
            f"""
            SELECT curr, CAST(SUM(n) AS BIGINT) AS n
            FROM read_parquet('{pq_path}')
            WHERE CAST(type AS VARCHAR) = 'link' AND n >= 10
            GROUP BY 1 ORDER BY n DESC LIMIT 10
            """
        ).pl()
        return out["curr"][0], int(out["n"][0])

    def _pandas_query(df):
        sub = df[(df["type"] == "link") & (df["n"] >= 10)]
        top = sub.groupby("curr", observed=True)["n"].sum().nlargest(10)
        return top.index[0], int(top.iloc[0])

    def _pandas_pq():
        df = pd.read_parquet(pq_path, columns=["curr", "type", "n"])
        df["type"] = df["type"].astype(str)
        return _pandas_query(df)

    def _pandas_tsv():
        parts = [
            pd.read_csv(
                p,
                sep="\t",
                header=None,
                names=["prev", "curr", "type", "n"],
                usecols=["curr", "type", "n"],
                dtype={"curr": "string", "type": "category", "n": "int64"},
                quoting=csv.QUOTE_NONE,
                keep_default_na=False,
            )
            for p in raw_files(raw_dir)
        ]
        return _pandas_query(pd.concat(parts, ignore_index=True))

    _variants = [
        ("pandas", "TSV", "pandas, eager", _pandas_tsv),
        ("pandas", "Parquet", "pandas, eager", _pandas_pq),
        ("Polars", "TSV", "Polars, eager", _polars_tsv_eager),
        ("Polars", "TSV", "Polars, lazy", _polars_tsv_lazy),
        ("Polars", "Parquet", "Polars, eager", _polars_pq_eager),
        ("Polars", "Parquet", "Polars, lazy", _polars_pq_lazy),
        ("DuckDB", "Parquet", "DuckDB, SQL", _duckdb_pq),
    ]

    _rows = []
    for _tool, _fmt, _label, _fn in _variants:
        _t, _res = _bench(_fn)
        _rows.append(
            {
                "narzedzie": _tool,
                "format": _fmt,
                "wariant": f"{_label} ({_fmt})",
                "czas_s": round(_t, 4),
                "top1": f"{_res[0]} ({_res[1]:,})",
            }
        )

    bench_df = pl.DataFrame(_rows)
    results_match = bench_df["top1"].n_unique() == 1

    fastest = bench_df.sort("czas_s").row(0, named=True)
    _tsv_base = bench_df.filter(pl.col("wariant") == "Polars, eager (TSV)")["czas_s"][0]
    speedup = _tsv_base / fastest["czas_s"]
    _pandas_best = bench_df.filter(pl.col("narzedzie") == "pandas")["czas_s"].min()
    speedup_vs_pandas = _pandas_best / fastest["czas_s"]

    best_per_tool = (
        bench_df.sort("czas_s")
        .group_by("narzedzie", maintain_order=True)
        .first()
        .sort("czas_s")
    )

    benchmarks = {
        "tsv_size_mb": round(tsv_mb, 2),
        "parquet_size_mb": round(pq_mb, 2),
        "saved_pct": round((1 - pq_mb / tsv_mb) * 100, 1),
    }
    return (
        bench_df,
        benchmarks,
        best_per_tool,
        fastest,
        results_match,
        speedup,
        speedup_vs_pandas,
    )


@app.cell
def _(con, pl, pq_path):
    # O6: agregacje w DuckDB bezpośrednio na pliku Parquet
    df_by_type = con.sql(
        f"""
        SELECT
            CAST(type AS VARCHAR) AS type,
            COUNT(*) AS edges_count,
            CAST(SUM(n) AS BIGINT) AS total_clicks
        FROM read_parquet('{pq_path}')
        GROUP BY 1
        ORDER BY total_clicks DESC
        """
    ).pl()

    df_top_curr = con.sql(
        f"""
        SELECT curr, CAST(SUM(n) AS BIGINT) AS total_clicks
        FROM read_parquet('{pq_path}')
        WHERE CAST(type AS VARCHAR) = 'link'
        GROUP BY 1
        ORDER BY total_clicks DESC
        LIMIT 15
        """
    ).pl()

    df_top_sources = con.sql(
        f"""
        SELECT prev, CAST(SUM(n) AS BIGINT) AS total_clicks
        FROM read_parquet('{pq_path}')
        WHERE prev LIKE 'other-%'
        GROUP BY 1
        ORDER BY total_clicks DESC
        LIMIT 10
        """
    ).pl()

    other_src_all = con.sql(
        f"""
        SELECT COALESCE(CAST(SUM(n) AS BIGINT), 0)
        FROM read_parquet('{pq_path}')
        WHERE prev LIKE 'other-%'
        """
    ).fetchall()[0][0]

    months_df = con.sql(
        f"""
        SELECT DISTINCT month FROM read_parquet('{pq_path}') ORDER BY 1
        """
    ).pl()
    months = months_df["month"].to_list()

    # liczby do wniosków (O9)
    total_clicks = int(df_by_type["total_clicks"].sum())
    link_clicks = int(df_by_type.filter(pl.col("type") == "link")["total_clicks"].sum())

    facts = {
        "total_clicks": total_clicks,
        "link_clicks": link_clicks,
        "other_src_all": int(other_src_all),
        "top1_name": df_top_curr["curr"][0],
        "top1_clicks": int(df_top_curr["total_clicks"][0]),
        "top10_clicks": int(df_top_curr.head(10)["total_clicks"].sum()),
        "src1_name": df_top_sources["prev"][0],
        "src1_clicks": int(df_top_sources["total_clicks"][0]),
        "n_months": len(months),
        "month_first": months[0],
        "month_last": months[-1],
    }
    return df_by_type, df_top_curr, df_top_sources, facts


@app.cell
def _(
    alt,
    bench_df,
    benchmarks,
    best_per_tool,
    df_by_type,
    df_top_curr,
    df_top_sources,
    facts,
    fastest,
    mo,
    results_match,
    speedup,
    speedup_vs_pandas,
):
    c1 = (
        alt.Chart(df_by_type.to_pandas())
        .mark_bar()
        .encode(
            x=alt.X("total_clicks:Q", title="Liczba kliknięć (n)"),
            y=alt.Y("type:N", sort="-x", title="Typ przejścia"),
            tooltip=["type:N", "edges_count:Q", "total_clicks:Q"],
        )
        .properties(title="1. Kliknięcia według typu przejścia", width=560, height=220)
    )

    c2 = (
        alt.Chart(df_top_curr.to_pandas())
        .mark_bar()
        .encode(
            x=alt.X("total_clicks:Q", title="Kliknięcia (type='link')"),
            y=alt.Y("curr:N", sort="-x", title="Artykuł docelowy"),
            tooltip=["curr:N", "total_clicks:Q"],
        )
        .properties(title="2. Top 15 artykułów docelowych (link)", width=560, height=340)
    )

    c3 = (
        alt.Chart(df_top_sources.to_pandas())
        .mark_bar()
        .encode(
            x=alt.X("total_clicks:Q", title="Kliknięcia"),
            y=alt.Y("prev:N", sort="-x", title="Źródło (other-*)"),
            tooltip=["prev:N", "total_clicks:Q"],
        )
        .properties(title="3. Top źródła ruchu other-*", width=560, height=260)
    )

    c4 = (
        alt.Chart(bench_df.to_pandas())
        .mark_bar()
        .encode(
            x=alt.X("czas_s:Q", title="Czas zapytania [s] (mediana z 3)"),
            y=alt.Y("wariant:N", sort="x", title="Narzędzie, format"),
            color=alt.Color("narzedzie:N", title="Narzędzie"),
            tooltip=["wariant:N", "czas_s:Q", "top1:N"],
        )
        .properties(title="4. Benchmark narzędzi: to samo zapytanie", width=560, height=260)
    )

    _tot = facts["total_clicks"]
    _link_pct = facts["link_clicks"] / _tot * 100
    _other_pct = facts["other_src_all"] / _tot * 100
    _src1_pct = facts["src1_clicks"] / facts["other_src_all"] * 100
    _top1_pct = facts["top1_clicks"] / facts["link_clicks"] * 100
    _top10_pct = facts["top10_clicks"] / facts["link_clicks"] * 100

    _match_txt = (
        "tak, wszystkie warianty zwracają ten sam wynik (kontrola poprawności)."
        if results_match
        else "NIE, wyniki się różnią, porównanie czasów należy traktować ostrożnie."
    )

    _best = "\n".join(
        ["**Najlepszy wariant dla każdego narzędzia:**", ""]
        + [
            f"- **{r['narzedzie']}**: {r['czas_s']} s ({r['wariant']})"
            for r in best_per_tool.iter_rows(named=True)
        ]
    )

    _interp = "\n".join(
        [
            f"**Interpretacja i decyzja techniczna:** najszybszy wariant to **{fastest['wariant']}** "
            f"({fastest['czas_s']} s), czyli **{speedup:.1f}×** szybciej niż Polars eager na TSV "
            f"i **{speedup_vs_pandas:.1f}×** szybciej niż najlepszy wariant pandas.",
            "",
            f"Parquet zajmuje {benchmarks['saved_pct']}% mniej miejsca niż TSV "
            f"({benchmarks['parquet_size_mb']} MB vs {benchmarks['tsv_size_mb']} MB), "
            "dlatego dalsza analiza działa na Parquet. pandas wczytuje dane eager do pamięci, "
            "a Polars i DuckDB filtrują i agregują kolumnowo. "
            "Spark pominięto: dla lokalnych plików narzut uruchomienia JVM przewyższałby zysk.",
        ]
    )

    _wnioski = "\n".join(
        [
            "## Wnioski dla decydenta",
            "",
            f"1. **Struktura ruchu:** przejścia wewnętrzne (`link`) to **{_link_pct:.1f}%** "
            f"wszystkich kliknięć ({facts['link_clicks']:,} z {_tot:,}).",
            f"2. **Źródła zewnętrzne:** ruch z `other-*` to **{_other_pct:.1f}%** kliknięć "
            f"({facts['other_src_all']:,}); największe źródło to `{facts['src1_name']}` "
            f"({_src1_pct:.1f}% ruchu `other-*`).",
            f"3. **Koncentracja:** najczęściej wybierany artykuł docelowy to "
            f"**{facts['top1_name']}** ({_top1_pct:.1f}% kliknięć `link`), "
            f"a top 10 artykułów daje **{_top10_pct:.1f}%**.",
            f"4. **Decyzja techniczna:** Parquet zmniejsza dane o {benchmarks['saved_pct']}% "
            f"i przyspiesza zapytanie {speedup:.1f}× względem Polars na TSV "
            f"oraz {speedup_vs_pandas:.1f}× względem pandas.",
            "",
            f"**Ograniczenia:** dane obejmują {facts['n_months']} mies. "
            f"({facts['month_first']} … {facts['month_last']}), więc sezonowość roczna "
            "nie jest widoczna; pary z `n < 10` są ukryte, co zaniża długi ogon rzadkich "
            "przejść; liczby opisują kliknięcia, a nie unikalnych użytkowników; "
            "pomiar czasu dotyczy jednej maszyny i jednego zapytania.",
        ]
    )

    mo.vstack(
        [
            mo.md("### 03. Analiza, pomiary i wizualizacje"),
            mo.md(
                "#### O7 i benchmark narzędzi: to samo zapytanie "
                "(top 10 `curr` dla `type='link'`, `n>=10`), rozgrzewka + mediana z 3 uruchomień"
            ),
            mo.ui.table(bench_df.to_pandas()),
            c4,
            mo.md(f"**Zgodność wyników:** {_match_txt}"),
            mo.md(_best),
            mo.md(_interp),
            c1,
            c2,
            c3,
            mo.md(_wnioski),
        ]
    )


if __name__ == "__main__":
    app.run()
