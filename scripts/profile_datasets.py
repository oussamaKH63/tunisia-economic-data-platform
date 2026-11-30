
from pathlib import Path
from collections import Counter
import json
import xml.etree.ElementTree as ET

import polars as pl
from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "raw"
REPORT_DIR = ROOT / "docs"
REPORT_FILE = REPORT_DIR / "profiling_report.json"

SEPARATORS = [",", ";", "\t", "|"]



def profile_csv(path: Path) -> dict:
    best_df = None
    best_separator = None

    # Try different separators without assuming the first row is a header.
    for separator in SEPARATORS:
        try:
            df = pl.read_csv(
                path,
                separator=separator,
                has_header=False,
                infer_schema=False,
                encoding="utf8-lossy",
                ignore_errors=True,
                truncate_ragged_lines=True,
            )

            if best_df is None or df.width > best_df.width:
                best_df = df
                best_separator = separator

        except Exception:
            continue

    if best_df is None:
        return {"error": "Could not read CSV with supported separators"}

    # Find the first row containing at least two non-empty cells.
    header_row = None

    for index, row in enumerate(best_df.iter_rows()):
        non_empty = [
            value for value in row
            if value is not None and str(value).strip()
        ]

        if len(non_empty) >= 2:
            header_row = index
            break

    if header_row is None:
        return {"error": "Could not detect CSV header"}

    # Extract and clean column names.
    headers = [
        str(value).strip() if value is not None else ""
        for value in best_df.row(header_row)
    ]

    headers = [
        name if name else (
            "category" if i == 0 else f"column_{i}"
        )
        for i, name in enumerate(headers)
    ]

    # Keep only rows after the detected header.
    data = best_df.slice(header_row + 1)
    data.columns = headers

    # Remove completely empty rows.
    data = data.filter(
        pl.any_horizontal([
            pl.col(column).is_not_null()
            & (pl.col(column).str.strip_chars() != "")
            for column in data.columns
        ])
    )

    null_counts = data.null_count().row(0, named=True)

    return {
        "format": "CSV",
        "separator": repr(best_separator),
        "header_row_index": header_row,
        "metadata_rows_before_header": header_row,
        "rows": data.height,
        "columns": data.width,
        "schema": {
            name: str(dtype)
            for name, dtype in data.schema.items()
        },
        "missing_values": null_counts,
        "duplicate_rows": data.height - data.unique().height,
        "sample": data.head(5).to_dicts(),
    }



def profile_excel(path: Path) -> dict:
    workbook = load_workbook(
        path,
        read_only=True,
        data_only=True
    )

    sheets = []

    for worksheet in workbook.worksheets:
        sample = []

        for row in worksheet.iter_rows(
            min_row=1,
            max_row=6,
            values_only=True
        ):
            sample.append([
                str(value) if value is not None else None
                for value in row
            ])

        sheets.append({
            "sheet_name": worksheet.title,
            "rows": worksheet.max_row,
            "columns": worksheet.max_column,
            "sample": sample,
        })

    workbook.close()

    return {
        "format": "Excel",
        "sheets": sheets,
    }


def profile_xml(path: Path) -> dict:
    tag_counts = Counter()
    root = ET.parse(path).getroot()

    for element in root.iter():
        tag_counts[element.tag] += 1

    return {
        "format": "XML",
        "root_element": root.tag,
        "total_elements": sum(tag_counts.values()),
        "most_common_tags": tag_counts.most_common(20),
        "root_attributes": root.attrib,
    }


def profile_file(path: Path) -> dict:
    print(f"Profiling: {path.name}")

    result = {
        "file_name": path.name,
        "relative_path": str(path.relative_to(ROOT)),
        "folder": path.parent.name,
        "size_bytes": path.stat().st_size,
    }

    try:
        extension = path.suffix.lower()

        if extension == ".csv":
            result.update(profile_csv(path))

        elif extension in [".xlsx", ".xlsm"]:
            result.update(profile_excel(path))

        elif extension == ".xml":
            result.update(profile_xml(path))

        else:
            result["status"] = "Unsupported format"

    except Exception as exc:
        result["error"] = str(exc)

    return result


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    files = [
        path
        for path in DATA_DIR.rglob("*")
        if path.is_file()
    ]

    results = []

    for path in files:
        results.append(profile_file(path))

    report = {
        "total_files": len(files),
        "files": results,
    }

    REPORT_FILE.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    print("\nProfiling completed!")
    print(f"Files inspected: {len(files)}")
    print(f"Report saved to: {REPORT_FILE}")


if __name__ == "__main__":
    main()
