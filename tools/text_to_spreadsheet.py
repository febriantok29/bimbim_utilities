import argparse
import csv
import importlib
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

MONTHS = [  # Indonesian and English; a statement may shorten them (Jun, Agu, Sept)
    ("januari", "january"), ("februari", "february"), ("maret", "march"), ("april",), ("mei", "may"), ("juni", "june"),
    ("juli", "july"), ("agustus", "august", "agt"), ("september",), ("oktober", "october"), ("november", "nopember"), ("desember", "december"),
]
DATE = re.compile(r"(\d{1,2})\s+([a-zA-Z]+)\.?\s+(\d{4})")
AMOUNT = re.compile(r"([+-]?)\s*Rp\s*([+-]?)\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?", re.IGNORECASE)


def parse_amount(raw: str) -> "int | float":
    """"-Rp10.000,50" -> -10000.5. Raises ValueError when it is not an amount."""
    match = AMOUNT.fullmatch(raw.strip().replace("\u2212", "-"))
    if not match:
        raise ValueError(raw)
    before, after, whole, cents = match.groups()
    value = int(whole.replace(".", ""))
    if cents and int(cents):
        value += int(cents.ljust(2, "0")) / 100
    return -value if "-" in (before, after) else value


def parse_date(raw: str) -> datetime:
    match = DATE.fullmatch(raw.strip())
    if not match:
        raise ValueError(raw)
    day, word, year = match.groups()
    month = next((n for n, names in enumerate(MONTHS, 1) if len(word) >= 3 and any(name.startswith(word.lower()) for name in names)), 0)
    return datetime(int(year), month, int(day))


def parse_transactions(raw_text: str) -> "tuple[list[dict[str, Any]], list[str]]":
    """(records, problems). A transaction is: initial, description, date, amount, one per line; the date is the anchor.
    Whatever has a date but cannot be read ends up in `problems`, never silently dropped or recorded as 0."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    records: list[dict[str, Any]] = []
    problems: list[str] = []
    start = 0  # first line that does not belong to the previous transaction
    for index, line in enumerate(lines):
        if index < start or not DATE.fullmatch(line):
            continue
        before = lines[start:index]
        description = before[-1] if before else ""
        amount_raw = lines[index + 1] if index + 1 < len(lines) else ""
        has_amount = bool(re.match(r"[+\-\u2212]?\s*Rp", amount_raw, re.IGNORECASE))
        start = index + (2 if has_amount else 1)
        what = f"{line}, {description or 'tanpa keterangan'}"
        try:
            date = parse_date(line)
        except ValueError:
            problems.append(f"{what}: tanggal tidak dikenal.")
            continue
        try:
            amount = parse_amount(amount_raw if has_amount else "")
        except ValueError:
            problems.append(f"{what}: nominal {amount_raw + ' tidak terbaca' if has_amount else 'tidak ada'}.")
            continue
        signed = any(sign in amount_raw for sign in "+-\u2212")
        if not signed:
            problems.append(f"{what}: tidak ada tanda + atau -, jadi tipenya dikosongkan.")
        records.append({
            "initial": before[-2] if len(before) > 1 else "",
            "description": description,
            "date": date.strftime("%Y-%m-%d"),
            "amount_raw": amount_raw,
            "amount": amount,
            "type": ("kredit" if amount > 0 else "debit") if signed else "",
        })
    return records, problems


def parse_records(raw_text: str) -> "list[dict[str, Any]]":
    return parse_transactions(raw_text)[0]

def export_csv(rows: list[dict[str, Any]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["initial", "description", "date", "amount_raw", "amount", "type"]
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

def export_xlsx(rows: list[dict[str, Any]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        openpyxl = importlib.import_module("openpyxl")
    except ImportError as exc:
        raise RuntimeError(
            "Untuk export .xlsx, install dulu: pip install openpyxl"
        ) from exc

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Transaksi"

    headers = ["initial", "description", "date", "amount_raw", "amount", "type"]
    sheet.append(headers)
    for row in rows:
        sheet.append([row[h] for h in headers])

    workbook.save(output_path)

def main() -> None:
    default_filename = datetime.now().strftime("export/%Y-%m-%d %H.%M - transaksi.xlsx")
    
    parser = argparse.ArgumentParser(
        description="Parse text transaksi dan export ke spreadsheet."
    )
    parser.add_argument("input", nargs="?", help="File teks transaksi (default: baca dari stdin)")
    parser.add_argument(
        "--output",
        default=default_filename,
        help=f"Path output file. Gunakan .xlsx atau .csv (default: {default_filename})",
    )
    args = parser.parse_args()

    records, problems = parse_transactions(Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read())
    for problem in problems:
        print(problem, file=sys.stderr)
    if not records:
        raise SystemExit("Tidak ada record valid yang berhasil diparse.")

    output_path = Path(args.output)
    suffix = output_path.suffix.lower()

    if suffix == ".csv":
        export_csv(records, output_path)
    elif suffix == ".xlsx":
        export_xlsx(records, output_path)
    else:
        raise SystemExit("Format output tidak didukung. Gunakan .xlsx atau .csv")

    print(f"Berhasil export {len(records)} transaksi ke: {output_path.absolute()}")

if __name__ == "__main__":
    main()