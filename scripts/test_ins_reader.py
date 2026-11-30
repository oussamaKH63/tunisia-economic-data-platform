
import sys
from pathlib import Path

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.ins_csv import read_ins_csv


file_path = (
    PROJECT_ROOT
    / "data/raw/ins/pci"
    / "Indice mensuel des prix à la consommation familiale - IPC (2015=100).csv"
)

df = read_ins_csv(file_path)

print("Shape:", df.shape)
print("\nSchema:")
print(df.schema)

print("\nData:")
print(df)
