Autor: Mykhailo Bakhmanov,nr. albumu: 22789

Temat projektu:
### 20. Jak wędrujemy po polskiej Wikipedii? 🟢
Comiesięczne zbiory „clickstream” mówią, z jakiej strony (lub wyszukiwarki) czytelnicy przechodzą na którą — to graf przejść
między artykułami. Zbiór jest dostępny także dla polskiej Wikipedii. Sprawdź, ile ruchu przychodzi z wyszukiwarek, a ile
z linków wewnętrznych, jakie są najpopularniejsze „ścieżki” i które artykuły są „ślepymi zaułkami”. Porównując kolejne miesiące,
zobaczysz sezonowość (matury, wakacje, święta) i nagłe wydarzenia. Kilka miesięcy daje ponad 10 mln przejść.

**Dane:** dumps.wikimedia.org/other/clickstream (TSV.gz, CC0, `plwiki`) · **Klucz:** nie · **Skala:** kilka mln wierszy/miesiąc → kilka miesięcy · **Laby:** 3, 4, 5

Żródło danych: https://dumps.wikimedia.org/other/clickstream/

Licencja danych: https://dumps.wikimedia.org/other/clickstream/readme.html(All Analytics datasets are available under the Creative Commons CC0 dedication.)

Rozmiar projectu:883MB

Instrukcja uruchomienia: 

1.uv sync
jeżeli trzeba zainstalować to piszemy:
uv add duckdb altair pandas pyarrow polars marimo
2.uv run python src/clickstream_io.py
3.uv run python src/download.py #pobieramy dane(TSV.gz)
4.uv run marimo edit notebooks/01_pozyskanie.py 
5.uv run marimo edit notebooks/02_jakosc.py
6.uv run marimo edit notebooks/03_analiza.py
7.uv run marimo edit notebooks/04_aplikacja.py


Struktura repozytorium:
projekt-bigdata-Bakhmanov/
├── pyproject.toml            # uv: name, requires-python = ">=3.14", zależności z dolnymi wersjami
├── .python-version           # 3.15
├── uv.lock                   # OBOWIĄZKOWO w repozytorium
├── README.md                 # temat, autor, dane (źródło, licencja, rozmiar), uruchomienie, wnioski, Wykorzystanie AI
├── .gitignore                # data/, .venv/, __marimo__/
├── notebooks/
│   ├── 01_pozyskanie.py      # pobranie/generowanie danych → data/raw/
│   ├── 02_jakosc.py          # raport jakości, poprawki → data/processed/*.parquet
│   ├── 03_analiza.py         # analiza, pomiary, wykresy, wnioski
│   └── 04_aplikacja.py       # (opcjonalnie) dashboard: uv run marimo run notebooks/04_aplikacja.py
├── src/                      # (opcjonalnie) wspólne funkcje importowane przez notatniki
├── data/                     # NIE commitujemy danych (zbyt duże) — tylko skrypty, które je tworzą
│   ├── raw/
│   └── processed/
└── docs/
    └── prezentacja.pdf

„Wykorzystanie AI” | + | claude.ai, gemini.google.com.
Przykład wykorzystania(Prompt):
1.Czy mój projekt spełnia te wymagania?(10. Lista kontrolna przed oddaniem)
2.Czy wszystkie wymagania znajdują się w moim projekcie?(3. Wymagania)
