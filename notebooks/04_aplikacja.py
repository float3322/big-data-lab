import marimo

__generated_with = "0.26.0"
app = marimo.App(width="wide")


@app.cell
def _():
    import marimo as mo
    import sys
    from pathlib import Path
    import duckdb
    import altair as alt

    return Path, alt, duckdb, mo, sys


@app.cell
def _(Path, duckdb, mo, sys):
    current_file = __file__ if "__file__" in globals() else None
    root = Path(current_file).resolve().parent.parent if current_file else Path.cwd()
    if Path.cwd().name in {"notebooks", "src"} and not current_file:
        root = Path.cwd().parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from src.clickstream_io import CLEAN_FILENAME

    pq_path = root / "data" / "processed" / CLEAN_FILENAME
    con = duckdb.connect()

    types_list = [
        r[0]
        for r in con.sql(
            f"SELECT DISTINCT CAST(type AS VARCHAR) FROM read_parquet('{pq_path}') ORDER BY 1"
        ).fetchall()
    ]

    type_dd = mo.ui.dropdown(options=types_list, value="link", label="Typ przejścia")
    top_k = mo.ui.slider(start=5, stop=30, step=5, value=15, label="Liczba top artykułów")
    return con, pq_path, top_k, type_dd


@app.cell
def _(alt, con, mo, pq_path, top_k, type_dd):
    safe_type = str(type_dd.value).replace("'", "''")
    df_top = con.sql(
        f"""
        SELECT
            curr,
            CAST(SUM(n) AS BIGINT) AS clicks
        FROM read_parquet('{pq_path}')
        WHERE CAST(type AS VARCHAR) = '{safe_type}'
        GROUP BY 1
        ORDER BY clicks DESC
        LIMIT {int(top_k.value)}
        """
    ).pl()

    chart = (
        alt.Chart(df_top.to_pandas())
        .mark_bar()
        .encode(
            x=alt.X("clicks:Q", title="Liczba kliknięć"),
            y=alt.Y("curr:N", sort="-x", title="Artykuł docelowy"),
            tooltip=["curr:N", "clicks:Q"],
        )
        .properties(height=380, title=f"Top {top_k.value} stron docelowych ({type_dd.value})")
    )

    mo.vstack(
        [
            mo.md("## Polish Wikipedia Clickstream (2026-10) — Dashboard"),
            mo.hstack([type_dd, top_k]),
            mo.stat(value=f"{int(df_top['clicks'].sum() or 0):,}", label="Kliknięcia w top-N"),
            chart,
            mo.ui.table(df_top.to_pandas()),
        ]
    )


if __name__ == "__main__":
    app.run()
