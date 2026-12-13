import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "lab4_graph" / "adjacency.csv"
EDGES = ROOT / "lab4_graph" / "edges.csv"
ANALYSIS = ROOT / "lab4_graph" / "analyze.py"
REPORT = ROOT / "lab4.md"


def main():
    with MATRIX.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))

    names = rows[0][1:]
    if len(names) != len(rows) - 1:
        raise SystemExit("adjacency.csv is not square")
    if [row[0] for row in rows[1:]] != names:
        raise SystemExit("row and column node names differ")

    for row in rows[1:]:
        if len(row) != len(names) + 1:
            raise SystemExit("adjacency.csv has an incomplete row")
        if any(value not in {"0", "1"} for value in row[1:]):
            raise SystemExit("adjacency.csv contains a value other than 0 or 1")

    matrix_edges = set()
    for row in rows[1:]:
        source = row[0]
        for target, value in zip(names, row[1:]):
            if value == "1":
                matrix_edges.add((source, target))

    with EDGES.open(encoding="utf-8", newline="") as handle:
        edge_rows = list(csv.DictReader(handle))
    edge_list_edges = {(row["source"], row["target"]) for row in edge_rows}
    if edge_list_edges != matrix_edges:
        raise SystemExit("adjacency.csv and edges.csv describe different graphs")

    for path in (ANALYSIS, REPORT):
        if not path.is_file():
            raise SystemExit(f"missing required lab 4 file: {path}")

    print("Lab 4 graph artifacts validated")


if __name__ == "__main__":
    main()
