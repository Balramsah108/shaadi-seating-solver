"""Assign guests to tables within capacity and wheelchair-access constraints."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from seating_assignment import solve, table_matches


MAX_GUESTS = 500
MAX_TABLES = 60


class SeatingInputError(ValueError):
    """An invalid guest list, table list, or set of assignments."""


@dataclass(frozen=True)
class Guest:
    id: str
    name: str
    needs_access: bool
    prefers_warmth: bool
    needs_warmth: bool = False


@dataclass(frozen=True)
class Table:
    id: str
    name: str
    capacity: int
    accessible: bool
    warm: bool


def read_text(record, field, label):
    value = record.get(field)
    if not isinstance(value, str) or not value.strip() or len(value) > 80:
        raise SeatingInputError(f"{label} needs a {field} of 1 to 80 characters.")
    return value.strip()


def read_flag(record, field, label):
    value = record.get(field)
    if not isinstance(value, bool):
        raise SeatingInputError(f"{label} needs a true or false value for {field}.")
    return value


def read_guest(record):
    if not isinstance(record, dict):
        raise SeatingInputError("Each guest must have an ID, name, and seating preferences.")
    guest_id = read_text(record, "id", "Each guest")
    return Guest(
        id=guest_id,
        name=read_text(record, "name", f"Guest {guest_id}"),
        needs_access=read_flag(record, "needsAccess", f"Guest {guest_id}"),
        prefers_warmth=read_flag(record, "prefersWarmth", f"Guest {guest_id}"),
        needs_warmth=read_flag({"needsWarmth": False, **record}, "needsWarmth", f"Guest {guest_id}"),
    )


def read_table(record):
    if not isinstance(record, dict):
        raise SeatingInputError("Each table must have an ID, name, capacity, and location details.")
    table_id = read_text(record, "id", "Each table")
    label = f"Table {table_id}"
    capacity = record.get("capacity")
    if type(capacity) is not int or not 1 <= capacity <= 100:
        raise SeatingInputError(f"{label} needs a whole-number capacity from 1 to 100.")
    return Table(
        id=table_id,
        name=read_text(record, "name", label),
        capacity=capacity,
        accessible=read_flag(record, "accessible", label),
        warm=read_flag(record, "warm", label),
    )


def read_wedding(payload):
    if not isinstance(payload, dict):
        raise SeatingInputError("Send the guests and tables as a JSON object.")
    guest_records = payload.get("guests")
    table_records = payload.get("tables")
    if not isinstance(guest_records, list) or len(guest_records) > MAX_GUESTS:
        raise SeatingInputError(f"Send a list of up to {MAX_GUESTS} guests.")
    if not isinstance(table_records, list) or not 1 <= len(table_records) <= MAX_TABLES:
        raise SeatingInputError(f"Send a list of 1 to {MAX_TABLES} tables.")

    guests = [read_guest(record) for record in guest_records]
    tables = [read_table(record) for record in table_records]
    if len({guest.id for guest in guests}) != len(guests):
        raise SeatingInputError("Every guest needs a unique ID.")
    if len({table.id for table in tables}) != len(tables):
        raise SeatingInputError("Every table needs a unique ID.")
    return guests, tables


def read_keep_apart(record, guests):
    if record == []:
        return ()
    ids = {guest.id for guest in guests}
    if (not isinstance(record, list) or len(record) != 2
            or any(not isinstance(guest_id, str) or guest_id not in ids for guest_id in record)
            or record[0] == record[1]):
        raise SeatingInputError("Choose two different guests to keep at separate tables.")
    return tuple(record)


def read_fixed_guests(records, assignments):
    if not isinstance(records, list) or len(records) > MAX_GUESTS // 2:
        raise SeatingInputError("Send the previously seated families as a list.")
    fixed = set()
    for family in records:
        if (not isinstance(family, list) or not 2 <= len(family) <= 6
                or not isinstance(assignments, dict)
                or any(not isinstance(guest_id, str) or guest_id not in assignments for guest_id in family)
                or len(set(family)) != len(family) or fixed.intersection(family)
                or any(assignments[guest_id] != assignments[family[0]] for guest_id in family)):
            raise SeatingInputError("Each confirmed family must already be seated together.")
        fixed.update(family)
    return fixed


def preferred_tables(guest, tables):
    eligible = [table for table in tables if table_matches(guest, table)]
    if guest.prefers_warmth:
        eligible.sort(key=lambda table: not table.warm)
    return eligible


def open_table(guest, tables, occupancy):
    return next(
        (table for table in preferred_tables(guest, tables) if occupancy[table.id] < table.capacity),
        None,
    )


def number_seats(guests, tables, assignments, reserved=None):
    numbers = dict(reserved or {})
    occupied = defaultdict(set)
    for guest_id, number in numbers.items():
        occupied[assignments[guest_id]].add(number)
    open_seats = {
        table.id: iter([number for number in range(1, table.capacity + 1) if number not in occupied[table.id]])
        for table in tables
    }
    for guest in guests:
        if guest.id in assignments and guest.id not in numbers:
            numbers[guest.id] = next(open_seats[assignments[guest.id]])
    return numbers


def read_seat_numbers(guests, tables, assignments, numbers):
    if numbers is None:
        return number_seats(guests, tables, assignments)
    if not isinstance(numbers, dict) or numbers.keys() != assignments.keys():
        raise SeatingInputError("The current plan needs one seat number for each seated guest.")
    capacities = {table.id: table.capacity for table in tables}
    occupied = set()
    for guest_id, number in numbers.items():
        table_id = assignments[guest_id]
        if type(number) is not int or not 1 <= number <= capacities[table_id]:
            raise SeatingInputError("The current plan contains a seat number outside its table capacity.")
        if (table_id, number) in occupied:
            raise SeatingInputError("The current plan assigns the same seat to more than one guest.")
        occupied.add((table_id, number))
    return numbers


def report_plan(guests, tables, assignments, keep_apart=(), *, previous=None, seat_numbers=None):
    occupancy = Counter(assignments.values())
    tables_by_id = {table.id: table for table in tables}
    unseated = []
    warmth_unmet = 0
    for guest in guests:
        table_id = assignments.get(guest.id)
        if table_id is None:
            reason = "All tables are full."
            if guest.needs_access and guest.needs_warmth:
                reason = "No seat meeting both wheelchair access and required warmth is available."
            elif guest.needs_access:
                reason = "No wheelchair-accessible seat is available."
            elif guest.needs_warmth:
                reason = "No required warm seat is available."
            if guest.id in keep_apart:
                reason = "No seat is available for this guest while meeting seating requirements and keeping the pair apart."
            unseated.append({"guestId": guest.id, "reason": reason})
        elif guest.prefers_warmth and not tables_by_id[table_id].warm:
            warmth_unmet += 1

    reserved = {
        guest_id: number for guest_id, number in (seat_numbers or {}).items()
        if assignments.get(guest_id) == previous[guest_id]
    }
    return {
        "assignments": assignments,
        "seatNumbers": number_seats(guests, tables, assignments, reserved),
        "remainingSeats": {table.id: table.capacity - occupancy[table.id] for table in tables},
        "seatedCount": len(assignments),
        "unseated": unseated,
        "warmthUnmet": warmth_unmet,
    }


def generate_plan(guests, tables, keep_apart=()):
    if keep_apart or any(guest.needs_warmth for guest in guests):
        assignments = solve(guests, tables, {table.id: table.capacity for table in tables}, keep_apart)
        return report_plan(guests, tables, assignments, keep_apart)

    assignments = {}
    occupancy = Counter()
    ordered_guests = sorted(guests, key=lambda guest: (not guest.needs_access, not guest.prefers_warmth))
    for guest in ordered_guests:
        table = open_table(guest, tables, occupancy)
        if table is not None:
            assignments[guest.id] = table.id
            occupancy[table.id] += 1
    return report_plan(guests, tables, assignments)


def validate_assignments(guests, tables, assignments, keep_apart=()):
    if not isinstance(assignments, dict):
        raise SeatingInputError("Generate a plan before adding a late RSVP.")
    guests_by_id = {guest.id: guest for guest in guests}
    tables_by_id = {table.id: table for table in tables}
    occupancy = Counter()
    for guest_id, table_id in assignments.items():
        if guest_id not in guests_by_id or not isinstance(table_id, str) or table_id not in tables_by_id:
            raise SeatingInputError("The current plan refers to an unknown guest or table.")
        table = tables_by_id[table_id]
        occupancy[table_id] += 1
        if occupancy[table_id] > table.capacity or not table_matches(guests_by_id[guest_id], table):
            raise SeatingInputError("The current plan violates table capacity, wheelchair access, or required warmth.")
    if keep_apart and keep_apart[0] in assignments and assignments.get(keep_apart[1]) == assignments[keep_apart[0]]:
        raise SeatingInputError("The current plan must keep the selected guests at separate tables.")
    return occupancy


def single_move(guest, guests, tables, assignments, occupancy):
    options = []
    for table in preferred_tables(guest, tables):
        for seated_guest in guests:
            if assignments.get(seated_guest.id) != table.id:
                continue
            destination = open_table(seated_guest, tables, occupancy)
            if destination is None:
                continue
            loses_warmth = seated_guest.prefers_warmth and table.warm and not destination.warm
            options.append((loses_warmth, seated_guest.id, table.id, destination.id))

    if not options:
        return None
    _, guest_id, before, after = min(options, key=lambda option: option[0])
    return {"guestId": guest_id, "fromTableId": before, "toTableId": after}


def preview_rsvp(guests, tables, assignments, new_guest, *, seat_numbers=None):
    if len(guests) >= MAX_GUESTS:
        raise SeatingInputError(f"The seating planner supports up to {MAX_GUESTS} guests.")
    if any(guest.id == new_guest.id for guest in guests):
        raise SeatingInputError("The late guest needs a unique ID.")

    occupancy = validate_assignments(guests, tables, assignments)
    seat_numbers = read_seat_numbers(guests, tables, assignments, seat_numbers)
    table = open_table(new_guest, tables, occupancy)
    proposed = assignments.copy()
    move = None
    if table is not None:
        table_id = table.id
    else:
        move = single_move(new_guest, guests, tables, assignments, occupancy)
        if move is None:
            reason = "No seat is available, even after trying a one-guest move."
            if new_guest.needs_access:
                reason = "No wheelchair-accessible seat is available with at most one guest move."
            return {"status": "manual-review", "reason": reason}
        table_id = move["fromTableId"]
        proposed[move["guestId"]] = move["toTableId"]
    proposed[new_guest.id] = table_id
    return {
        "status": "ready",
        "guestTableId": table_id,
        "move": move,
        "plan": report_plan([*guests, new_guest], tables, proposed, previous=assignments, seat_numbers=seat_numbers),
    }
