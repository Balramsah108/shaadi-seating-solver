"""Minimum-cost seating with capacity, guest requirements, and one separated pair."""

from collections import defaultdict
from dataclasses import dataclass
from heapq import heappop, heappush
from math import inf


@dataclass
class Edge:
    to: int
    reverse: int
    seats: int
    cost: int


def add_edge(graph, start, end, seats, cost=0):
    forward = Edge(end, len(graph[end]), seats, cost)
    graph[end].append(Edge(start, len(graph[start]), 0, -cost))
    graph[start].append(forward)
    return forward


def place_guests(graph, sink, count):
    """Send as many guests as possible along each cheapest assignment path."""
    # Potentials let Dijkstra handle reverse edges that undo an earlier placement.
    potential = [0] * len(graph)
    while count:
        distance = [inf] * len(graph)
        previous = [None] * len(graph)
        distance[0] = 0
        queue = [(0, 0)]
        while queue:
            cost, node = heappop(queue)
            if cost != distance[node]:
                continue
            for index, edge in enumerate(graph[node]):
                if edge.seats == 0:
                    continue
                next_cost = cost + edge.cost + potential[node] - potential[edge.to]
                if next_cost < distance[edge.to]:
                    distance[edge.to] = next_cost
                    previous[edge.to] = (node, index)
                    heappush(queue, (next_cost, edge.to))

        if previous[sink] is None:
            return False
        for node, cost in enumerate(distance):
            if cost != inf:
                potential[node] += cost

        node = sink
        path = []
        while node != 0:
            parent, index = previous[node]
            edge = graph[parent][index]
            path.append((edge, graph[node][edge.reverse]))
            node = parent
        seats = min(edge.seats for edge, _ in path)
        for edge, reverse in path:
            edge.seats -= seats
            reverse.seats += seats
        count -= seats
    return True


def table_matches(guest, table):
    return (table.accessible or not guest.needs_access) and (table.warm or not guest.needs_warmth)


def solve(guests, tables, capacities, keep_apart=(), *, previous=None, fixed=()):
    """Maximize seats for an initial plan, or preserve all seats while reseating."""
    groups = defaultdict(list)
    for guest in guests:
        current = previous[guest.id] if previous is not None else None
        groups[(guest.needs_access, guest.needs_warmth, guest.prefers_warmth,
                current, guest.id in keep_apart, guest.id in fixed)].append(guest)

    first_table = len(groups) + 1
    first_pair_slot = first_table + len(tables)
    sink = first_pair_slot + (len(tables) if keep_apart else 0)
    graph = [[] for _ in range(sink + 1)]
    for index, table in enumerate(tables):
        add_edge(graph, first_table + index, sink, capacities[table.id])
        if keep_apart:
            # Both separated guests share a one-seat gate into each table.
            add_edge(graph, first_pair_slot + index, first_table + index, 1)

    choices = []
    move_cost = len(guests) + 1
    unseated_cost = move_cost * move_cost
    for node, (group, members) in enumerate(groups.items(), start=1):
        needs_access, needs_warmth, prefers_warmth, current, separated, locked = group
        add_edge(graph, 0, node, len(members))
        edges = []
        for index, table in enumerate(tables):
            if not table_matches(members[0], table) or (locked and table.id != current):
                continue
            changed = previous is not None and current != table.id
            cost = move_cost * changed + (prefers_warmth and not table.warm)
            target = (first_pair_slot if separated else first_table) + index
            edge = add_edge(graph, node, target, len(members), cost)
            edges.append((table.id, edge))
        if previous is None:
            cost = unseated_cost + move_cost * (needs_access or needs_warmth)
            add_edge(graph, node, sink, len(members), cost)
        choices.append((members, edges))

    if not place_guests(graph, sink, len(guests)):
        return None
    assignments = {}
    for members, edges in choices:
        pending = iter(members)
        for table_id, edge in edges:
            for _ in range(len(members) - edge.seats):
                assignments[next(pending).id] = table_id
    return assignments
