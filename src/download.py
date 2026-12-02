import gzip
import shutil
import urllib.request
from pathlib import Path

from clickstream_io import MONTHS, raw_filename

USER_AGENT = "bigdata-clickstream-student-project/1.0 (student project; your_email@example.com)"


def download_month(month: str, raw_dir: Path) -> None:
    target = raw_dir / raw_filename(month)
    if target.exists():
        print(f"[{month}] już istnieje")
        return
    url = f"https://dumps.wikimedia.org/other/clickstream/{month}/{raw_filename(month)}.gz"
    gz_path = target.with_suffix(".tsv.gz")
    print(f"[{month}] pobieranie {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req) as resp, open(gz_path, "wb") as f_out:
        shutil.copyfileobj(resp, f_out)
    with gzip.open(gz_path, "rb") as f_in, open(target, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    gz_path.unlink()


def main():
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for month in MONTHS:
        download_month(month, raw_dir)
    print("Gotowe.")


if __name__ == "__main__":
    main()