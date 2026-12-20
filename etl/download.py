"""Step 1: download the Online Retail II dataset from UCI.

Run from the project folder:  python -m etl.download
"""

import io
import zipfile

import requests

from etl.config import RAW_DIR, RAW_FILE

DATA_PAGE = "https://archive.ics.uci.edu/dataset/502/online+retail+ii"
DATA_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"


def main() -> None:
    if RAW_FILE.exists():
        print(f"Already downloaded: {RAW_FILE}")
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print("Downloading about 44 MB from UCI...")

    try:
        response = requests.get(DATA_URL, timeout=300)
        response.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            excel_name = next(
                name for name in archive.namelist() if name.lower().endswith(".xlsx")
            )
            RAW_FILE.write_bytes(archive.read(excel_name))
    except (requests.RequestException, zipfile.BadZipFile, StopIteration) as error:
        raise SystemExit(
            f"Automatic download failed: {error}\n"
            f"Download it by hand from {DATA_PAGE}\n"
            f"Then unzip it and save the Excel file as {RAW_FILE}"
        )

    print(f"Saved: {RAW_FILE}")


if __name__ == "__main__":
    main()
