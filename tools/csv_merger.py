import pandas as pd
import glob
import os
from pathlib import Path
from datetime import datetime

input_folder = './import/foo'
export_folder = './export/foo'


DATE_COLUMN = 'Tanggal / Date'


def read_statement(path) -> pd.DataFrame:
    """The dated rows of one bank statement (4 lines above the header). Every value stays exactly as written."""
    try:
        df = pd.read_csv(path, skiprows=4, dtype=str, keep_default_na=False)
    except (ValueError, OSError) as e:  # pandas parser errors and wrong encodings are ValueErrors
        raise ValueError("Tidak bisa dibaca sebagai CSV mutasi.") from e
    if DATE_COLUMN not in df.columns:
        raise ValueError(f"Bukan format mutasi blu (kolom \"{DATE_COLUMN}\" tidak ada).")
    df = df[df[DATE_COLUMN].astype(str).str.match(r'^\d{2}/\d{2}/\d{4}', na=False)]
    if df.empty:
        raise ValueError("Tidak ada transaksi di file ini.")
    return df.fillna('')


def merge_statements(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """One table, oldest first. Transactions of the same day keep the order they had."""
    merged = pd.concat(frames, ignore_index=True).fillna('')
    dates = pd.to_datetime(merged[DATE_COLUMN].str[:10], format='%d/%m/%Y', errors='coerce')
    return merged.assign(_date=dates).sort_values('_date', kind='stable').drop(columns='_date').reset_index(drop=True)


def merge_csvs(csv_paths: list[Path]) -> pd.DataFrame:
    frames = []
    for file in csv_paths:
        try:
            frames.append(read_statement(file))
        except ValueError as e:
            print(f"{os.path.basename(file)} dilewati: {e}")
    return merge_statements(frames) if frames else pd.DataFrame()


def main() -> None:
    os.makedirs(export_folder, exist_ok=True)
    file_pattern = os.path.join(input_folder, '*.csv')
    csv_files = glob.glob(file_pattern)

    print(f"Ditemukan {len(csv_files)} file CSV. Memulai proses merge...")
    merged_df = merge_csvs([Path(f) for f in csv_files])

    if not merged_df.empty:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_name = f"{timestamp}_Mutasi_Urut_Bersih.csv"
        output_filepath = os.path.join(export_folder, file_name)

        merged_df.to_csv(output_filepath, index=False)

        print(f"\nSukses! Data telah diurutkan dengan benar secara kronologis.")
        print(f"File disimpan sebagai: {output_filepath}")
        print(f"Total baris transaksi murni yang berhasil diamankan: {len(merged_df)} baris.")
    else:
        print("Tidak ada data yang berhasil digabungkan.")


if __name__ == "__main__":
    main()
