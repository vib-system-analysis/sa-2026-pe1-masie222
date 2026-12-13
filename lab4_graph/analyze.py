import argparse
import csv
from collections import deque
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
MATRIX_PATH = BASE_DIR / "adjacency.csv"
EDGES_PATH = BASE_DIR / "edges.csv"
TARGET = "Ranking_UI"
SOURCE_PAIRS = ("Candidate", "Vacancy_Source")


def read_matrix(path):
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    names = rows[0][1:]
    matrix = {}
    for row in rows[1:]:
        row_name = row[0]
        matrix[row_name] = {
            col_name: int(value)
            for col_name, value in zip(names, row[1:])
        }
    if set(matrix) != set(names) or any(set(row) != set(names) for row in matrix.values()):
        raise ValueError("Матрица должна быть квадратной и иметь одинаковые имена строк и столбцов")
    return names, matrix


def read_edges(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def adjacency_from_matrix(names, matrix):
    return {
        source: [target for target in names if matrix[source][target] == 1]
        for source in names
    }


def adjacency_from_edges(names, edges):
    adjacency = {name: [] for name in names}
    for edge in edges:
        source = edge["source"]
        target = edge["target"]
        if source not in adjacency or target not in adjacency:
            raise ValueError(f"Неизвестный узел в ребре: {source} -> {target}")
        adjacency[source].append(target)
    return adjacency


def validate(matrix, matrix_adjacency, edge_adjacency):
    for source in matrix_adjacency:
        if set(matrix_adjacency[source]) != set(edge_adjacency[source]):
            raise ValueError(
                f"Несогласованная матрица и edge list для узла {source}: "
                f"{matrix_adjacency[source]} != {edge_adjacency[source]}"
            )


def shortest_path(adjacency, start, removed=None):
    if start == removed:
        return {}
    distance = {start: 0}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for neighbor in adjacency[node]:
            if neighbor == removed or neighbor in distance:
                continue
            distance[neighbor] = distance[node] + 1
            queue.append(neighbor)
    return distance


def weak_components(names, adjacency, removed=None):
    undirected = {name: set() for name in names if name != removed}
    for source in names:
        if source == removed:
            continue
        for target in adjacency[source]:
            if target == removed:
                continue
            undirected[source].add(target)
            undirected[target].add(source)

    components = []
    unseen = set(undirected)
    while unseen:
        start = unseen.pop()
        component = {start}
        queue = deque([start])
        while queue:
            node = queue.popleft()
            for neighbor in undirected[node]:
                if neighbor in unseen:
                    unseen.remove(neighbor)
                    component.add(neighbor)
                    queue.append(neighbor)
        components.append(sorted(component))
    return components


def betweenness(names, adjacency, removed=None):
    scores = {name: 0.0 for name in names if name != removed}
    for start in names:
        if start == removed:
            continue
        stack = []
        predecessors = {node: [] for node in names if node != removed}
        paths = {node: 0 for node in names if node != removed}
        paths[start] = 1
        distance = {node: -1 for node in names if node != removed}
        distance[start] = 0
        queue = deque([start])

        while queue:
            node = queue.popleft()
            stack.append(node)
            for neighbor in adjacency[node]:
                if neighbor == removed:
                    continue
                if distance[neighbor] < 0:
                    queue.append(neighbor)
                    distance[neighbor] = distance[node] + 1
                if distance[neighbor] == distance[node] + 1:
                    paths[neighbor] += paths[node]
                    predecessors[neighbor].append(node)

        dependency = {node: 0.0 for node in names if node != removed}
        while stack:
            node = stack.pop()
            for predecessor in predecessors[node]:
                if paths[node]:
                    dependency[predecessor] += (
                        paths[predecessor] / paths[node]
                    ) * (1 + dependency[node])
            if node != start:
                scores[node] += dependency[node]
    return {name: round(scores[name] / 2, 3) for name in scores}


def render_mermaid(names, edges, path):
    lines = ["flowchart LR"]
    for edge in edges:
        flow = edge["flow"].replace('"', "'")
        lines.append(f'  {edge["source"]} -->|{flow}| {edge["target"]}')
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Анализ графа лабораторной 4")
    parser.add_argument("--render-mermaid", type=Path)
    args = parser.parse_args()

    names, matrix = read_matrix(MATRIX_PATH)
    edges = read_edges(EDGES_PATH)
    matrix_adjacency = adjacency_from_matrix(names, matrix)
    edge_adjacency = adjacency_from_edges(names, edges)
    validate(matrix, matrix_adjacency, edge_adjacency)

    if args.render_mermaid:
        render_mermaid(names, edges, args.render_mermaid)

    print("Степени вершин")
    for name in names:
        incoming = sum(matrix[source][name] for source in names)
        outgoing = sum(matrix[name][target] for target in names)
        print(f"{name}: вход={incoming}, выход={outgoing}")

    print("\nКратчайшие пути до Ranking_UI")
    for source in SOURCE_PAIRS:
        distance = shortest_path(matrix_adjacency, source)
        print(f"{source} -> Ranking_UI: {distance.get(TARGET, 'недостижимо')}")

    print("\nСлабые компоненты исходного графа")
    for index, component in enumerate(weak_components(names, matrix_adjacency), 1):
        print(f"{index}: {', '.join(component)}")

    print("\nBetweenness centrality")
    centrality = betweenness(names, matrix_adjacency)
    for name, score in sorted(centrality.items(), key=lambda item: item[1], reverse=True):
        print(f"{name}: {score}")

    print("\nАнализ удаления узла")
    impact = []
    for removed in names:
        distances = {
            source: shortest_path(matrix_adjacency, source, removed).get(TARGET)
            for source in SOURCE_PAIRS
        }
        lost_sources = sum(distance is None for distance in distances.values())
        components = weak_components(names, matrix_adjacency, removed)
        impact.append((lost_sources, len(components), removed, distances))

    for lost_sources, components, removed, distances in sorted(
        impact, key=lambda item: (-item[0], -item[1], item[2])
    ):
        if lost_sources:
            detail = ", ".join(
                f"{source}={'недостижимо' if distance is None else distance}"
                for source, distance in distances.items()
            )
            print(
                f"{removed}: потеряно источников={lost_sources}; "
                f"компонент после удаления={components}; {detail}"
            )

    critical = [
        item
        for item in impact
        if item[0] == len(SOURCE_PAIRS) and item[2] != TARGET
    ]
    if critical:
        print("\nКритические для обеих исходных веток узлы")
        for _, components, removed, distances in sorted(critical, key=lambda item: item[2]):
            print(f"{removed}: обе ветки теряют достижимость до Ranking_UI")
        ranked = sorted(
            (centrality[name], name) for _, _, name, _ in critical
        )
        winner = ranked[-1][1]
        print(f"\nКандидат в точку отказа по центральности: {winner}")
    else:
        print("\nНет узла, удаление которого одновременно разрывает обе ветки")


if __name__ == "__main__":
    main()
