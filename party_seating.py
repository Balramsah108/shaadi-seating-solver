"""Compare seating options for a late family that must sit together."""

from dataclasses import dataclass
from heapq import heappop, heappush
from math import inf

from seating import (
    SeatingInputError,
    read_guest,
    report_plan,
    table_matches,
    validate_assignments,
)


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
    """Send one guest at a time along a cheapest remaining assignment path."""
    # Potentials let Dijkstra handle reverse edges that undo an earlier placement.
    potential = [0] * len(graph)
    for _ in range(count):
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
        while node != 0:
            parent, index = previous[node]
            edge = graph[parent][index]
            edge.seats -= 1
            graph[node][edge.reverse].seats += 1
            node = parent
    return True


def reseat(guests, tables, assignments, family_table, family_size):
    """Reserve a table for the family, then minimize existing guest moves."""
    first_table = len(guests) + 1
    sink = first_table + len(tables)
    graph = [[] for _ in range(sink + 1)]
    choices = {}
    # A move outweighs all possible differences in existing guests' warmth requests.
    move_cost = len(guests) + 1
    for node, guest in enumerate(guests, start=1):
        add_edge(graph, 0, node, 1)
        choices[guest.id] = []
        for table_node, table in enumerate(tables, start=first_table):
            if table_matches(guest, table):
                change = assignments[guest.id] != table.id
                cost = move_cost * change + (guest.prefers_warmth and not table.warm)
                edge = add_edge(graph, node, table_node, 1, cost)
                choices[guest.id].append((table.id, edge))

    for table_node, table in enumerate(tables, start=first_table):
        seats = table.capacity - (family_size if table.id == family_table.id else 0)
        add_edge(graph, table_node, sink, seats)

    if not place_guests(graph, sink, len(guests)):
        return None
    return {
        guest_id: next(table_id for table_id, edge in edges if edge.seats == 0)
        for guest_id, edges in choices.items()
    }


def read_family(records):
    if not isinstance(records, list) or not 2 <= len(records) <= 6:
        raise SeatingInputError("Enter between two and six guests to seat together.")
    return [read_guest(record) for record in records]


def preview_family(guests, tables, assignments, family):
    if len(guests) + len(family) > 100:
        raise SeatingInputError("The seating planner supports up to 100 guests.")
    all_guests = [*guests, *family]
    if len({guest.id for guest in all_guests}) != len(all_guests):
        raise SeatingInputError("Every guest needs a unique ID.")

    occupancy = validate_assignments(guests, tables, assignments)
    seated = [guest for guest in guests if guest.id in assignments]
    available = sum(table.capacity for table in tables) - len(seated)
    if available < len(family):
        seat_count = f"{available} seat remains" if available == 1 else f"{available} seats remain"
        return {
            "status": "manual-review",
            "reason": f"The family has {len(family)} guests, and only {seat_count}.",
        }

    accessible_seats = sum(table.capacity for table in tables if table.accessible)
    seated_access_requests = sum(guest.needs_access for guest in seated)
    family_warmth_requests = sum(guest.prefers_warmth for guest in family)
    warm_seats = sum(table.capacity for table in tables if table.warm)
    seated_warmth_requests = sum(guest.prefers_warmth for guest in seated)
    options = {}
    for table in sorted(tables, key=lambda candidate: occupancy[candidate.id] - candidate.capacity):
        if table.capacity < len(family) or not all(table_matches(guest, table) for guest in family):
            continue
        if table.accessible and accessible_seats - len(family) < seated_access_requests:
            continue
        family_misses = 0 if table.warm else family_warmth_requests
        moves_needed = max(0, occupancy[table.id] + len(family) - table.capacity)
        warm_seats_left = warm_seats - (len(family) if table.warm else 0)
        minimum_misses = max(0, seated_warmth_requests - warm_seats_left) + family_misses
        best = options.get(family_misses)
        if best and (moves_needed, minimum_misses) >= (len(best["moves"]), best["plan"]["warmthUnmet"]):
            continue

        if moves_needed == 0:
            proposal = assignments.copy()
        else:
            proposal = reseat(seated, tables, assignments, table, len(family))
            if proposal is None:
                continue

        moves = [
            {"guestId": guest.id, "fromTableId": assignments[guest.id], "toTableId": proposal[guest.id]}
            for guest in seated
            if assignments[guest.id] != proposal[guest.id]
        ]
        proposal.update({guest.id: table.id for guest in family})
        plan = report_plan(all_guests, tables, proposal)
        if not best or (len(moves), plan["warmthUnmet"]) < (len(best["moves"]), best["plan"]["warmthUnmet"]):
            options[family_misses] = {
                "guestTableId": table.id,
                "moves": moves,
                "familyWarmthUnmet": family_misses,
                "plan": plan,
            }

    if not options:
        return {
            "status": "manual-review",
            "reason": "No table can seat the whole family while keeping all currently seated guests within capacity and wheelchair access rules.",
        }

    fewest_moves = min(options.values(), key=lambda option: (len(option["moves"]), option["plan"]["warmthUnmet"]))
    warmest = options[min(options)]
    selected = [{"label": "Fewest moves", **fewest_moves}]
    if warmest["familyWarmthUnmet"] < fewest_moves["familyWarmthUnmet"]:
        selected.append({"label": "Warm family table", **warmest})
    return {"status": "ready", "options": selected}
