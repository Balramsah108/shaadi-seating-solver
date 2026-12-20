"""Compare seating options for a late family that must sit together."""

from seating import (
    MAX_GUESTS,
    SeatingInputError,
    read_guest,
    read_seat_numbers,
    report_plan,
    table_matches,
    validate_assignments,
)
from seating_assignment import solve


def read_family(records):
    if not isinstance(records, list) or not 2 <= len(records) <= 6:
        raise SeatingInputError("Enter between two and six guests to seat together.")
    return [read_guest(record) for record in records]


def preview_family(guests, tables, assignments, family, keep_apart=(), *, fixed=(), seat_numbers=None):
    if len(guests) + len(family) > MAX_GUESTS:
        raise SeatingInputError(f"The seating planner supports up to {MAX_GUESTS} guests.")
    all_guests = [*guests, *family]
    if len({guest.id for guest in all_guests}) != len(all_guests):
        raise SeatingInputError("Every guest needs a unique ID.")

    occupancy = validate_assignments(guests, tables, assignments, keep_apart)
    seat_numbers = read_seat_numbers(guests, tables, assignments, seat_numbers)
    seated = [guest for guest in guests if guest.id in assignments]
    available = sum(table.capacity for table in tables) - len(seated)
    if available < len(family):
        seat_count = f"{available} seat remains" if available == 1 else f"{available} seats remain"
        return {
            "status": "manual-review",
            "reason": ("Every seat is occupied." if len(family) == 1
                       else f"The family has {len(family)} guests, and only {seat_count}."),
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
            capacities = {candidate.id: candidate.capacity for candidate in tables}
            capacities[table.id] -= len(family)
            proposal = solve(seated, tables, capacities, keep_apart, previous=assignments, fixed=fixed)
            if proposal is None:
                continue

        moves = [
            {"guestId": guest.id, "fromTableId": assignments[guest.id], "toTableId": proposal[guest.id]}
            for guest in seated
            if assignments[guest.id] != proposal[guest.id]
        ]
        proposal.update({guest.id: table.id for guest in family})
        plan = report_plan(all_guests, tables, proposal, keep_apart, previous=assignments, seat_numbers=seat_numbers)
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
            "reason": ("No seat is available for this guest" if len(family) == 1
                       else "No table can seat the whole family")
            + " while preserving table capacity, wheelchair access, required warmth, and existing seating rules.",
        }

    fewest_moves = min(options.values(), key=lambda option: (len(option["moves"]), option["plan"]["warmthUnmet"]))
    warmest = options[min(options)]
    selected = [{"label": "Fewest moves", **fewest_moves}]
    if warmest["familyWarmthUnmet"] < fewest_moves["familyWarmthUnmet"]:
        selected.append({"label": "Warm family table" if len(family) > 1 else "Warm table", **warmest})
    return {"status": "ready", "options": selected}
