
from pathlib import Path

import polars as pl


def read_ins_csv(file_path: str | Path) -> pl.DataFrame:
    """
    Read an INS CSV file and skip its metadata and empty rows.

    Assumes the actual column header is the first row
    containing at least two non-empty cells.
    """

    file_path = Path(file_path)

    # Read the CSV without treating the first row as a header.
    raw = pl.read_csv(
        file_path,
        separator=";",
        has_header=False,
        infer_schema=False,
        encoding="utf8-lossy",
        truncate_ragged_lines=True,
    )

    # Find the row containing the actual column names.
    header_row = None

    for index, row in enumerate(raw.iter_rows()):
        non_empty_cells = [
            value for value in row
            if value is not None and str(value).strip()
        ]

        if len(non_empty_cells) >= 2:
            header_row = index
            break

    if header_row is None:
        raise ValueError(f"Could not find a header in {file_path}")

    # Extract column names.
    headers = [
    str(value).strip() if value is not None else f"column_{i}"
    for i, value in enumerate(raw.row(header_row))
]

    # Replace empty column names.
    headers = [
        name if name else f"column_{i}"
        for i, name in enumerate(headers)
    ]

    # Extract observations after the header.
    data = raw.slice(header_row + 1)

    # Remove completely empty rows.
    data = data.filter(
        pl.any_horizontal([
            pl.col(column).is_not_null()
            & (pl.col(column).str.strip_chars() != "")
            for column in data.columns
        ])
    )

    # Assign the actual column names.
    data.columns = headers

    # Give the first column a meaningful name when the source header was blank.
    if "column_0" in data.columns:
        data = data.rename({"column_0": "category"})
    
    return data
