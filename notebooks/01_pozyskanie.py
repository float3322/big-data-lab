import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys
    import marimo as mo
    from pathlib import Path

    return Path, mo, sys


@app.cell
def _(Path, sys):
    current_file = __file__ if "__file__" in globals() else None
    root = Path(current_file).resolve().parent.parent if current_file else Path.cwd()
    if Path.cwd().name in {"notebooks", "src"} and not current_file:
        root = Path.cwd().parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from src.clickstream_io import raw_files, read_raw_clickstream

    raw_dir = root / "data" / "raw"
    files = raw_files(raw_dir)
    df_raw = read_raw_clickstream(raw_dir)
    size_mb = sum(p.stat().st_size for p in files) / (1024 * 1024)
    return df_raw, files, raw_dir, size_mb


@app.cell
def _(df_raw, files, mo, raw_dir, size_mb):
    per_month = df_raw.group_by("month").len().sort("month").rename({"len": "wiersze"})
    schema_str = ", ".join(f"{k}: {v}" for k, v in df_raw.schema.items())
    o1 = "spełnione" if df_raw.height >= 10_000_000 else "NIESPEŁNIONE"

    mo.vstack(
        [
            mo.md(
                f"""
                ### Pozyskanie danych (clickstream plwiki)
                - **Katalog:** `{raw_dir}`
                - **Liczba plików:** **{len(files)}**
                - **Łączny rozmiar plików:** **{size_mb:.2f} MB**
                - **Liczba wierszy po scaleniu:** **{df_raw.height:,}** (wymagane ≥ 10 000 000: {o1})
                - **Schemat:** `{schema_str}`
                """
            ),
            mo.ui.table(per_month.to_pandas()),
        ]
    )


if __name__ == "__main__":
    app.run()
