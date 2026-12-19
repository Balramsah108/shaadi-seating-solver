import json
import unittest
from dataclasses import replace
from pathlib import Path

from seating import Guest, SeatingInputError, Table, generate_plan, preview_rsvp, read_wedding


def sample_wedding():
    path = Path(__file__).resolve().parents[1] / "sample-wedding.json"
    return json.loads(path.read_text(encoding="utf-8"))


class SeatingPlanTests(unittest.TestCase):
    def test_requires_warmth_and_does_not_put_separated_guests_at_the_only_warm_table(self):
        guests = [Guest("a", "Asha", False, False, True), Guest("b", "Om", False, False, True)]
        tables = [Table("warm", "Warm", 2, True, True), Table("cold", "Cold", 2, True, False)]
        plan = generate_plan(guests, tables, ("a", "b"))
        self.assertEqual(list(plan["assignments"].values()), ["warm"])
        self.assertEqual(plan["seatedCount"], 1)
        self.assertEqual(len(plan["unseated"]), 1)

    def test_sample_seats_everyone_within_capacity_and_access(self):
        guests, tables = read_wedding(sample_wedding())
        plan = generate_plan(guests, tables)
        self.assertEqual(plan["seatedCount"], 20)
        self.assertEqual(plan["unseated"], [])
        self.assertEqual(plan["remainingSeats"], {"A": 0, "B": 0, "C": 0, "D": 4})
        self.assertEqual(plan["warmthUnmet"], 0)
        self.assertEqual(plan["assignments"]["g06"], "A")
        for guest in guests:
            if guest.needs_access:
                self.assertEqual(plan["assignments"][guest.id], "A")

    def test_access_is_required_and_warmth_is_a_preference(self):
        guests = [Guest("warm", "Riya", False, True), Guest("access", "Asha", True, True)]
        tables = [Table("warm", "Warm", 1, False, True), Table("access", "Access", 1, True, False)]
        plan = generate_plan(guests, tables)
        self.assertEqual(plan["assignments"], {"access": "access", "warm": "warm"})
        self.assertEqual(plan["warmthUnmet"], 1)

    def test_accessible_seat_is_not_taken_by_an_earlier_guest(self):
        tables = [Table("A", "Marigold", 1, True, True)]
        guests = [Guest("early", "Riya", False, True), Guest("needs", "Leela", True, False)]
        plan = generate_plan(guests, tables)
        self.assertEqual(plan["assignments"], {"needs": "A"})
        self.assertEqual(plan["unseated"], [{"guestId": "early", "reason": "All tables are full."}])

    def test_unavailable_access_is_reported_even_with_space_elsewhere(self):
        tables = [Table("A", "Marigold", 1, False, True)]
        plan = generate_plan([Guest("g01", "Asha", True, False)], tables)
        self.assertEqual(plan["remainingSeats"], {"A": 1})
        self.assertEqual(plan["unseated"][0]["reason"], "No wheelchair-accessible seat is available.")

    def test_rejects_duplicate_guest_ids_invalid_capacity_and_missing_flags(self):
        mutations = [
            (lambda data: data["guests"].append(data["guests"][0]), "unique ID"),
            (lambda data: data["tables"].append(data["tables"][0]), "unique ID"),
            (lambda data: data["tables"][0].update(capacity=True), "capacity"),
            (lambda data: data["guests"][0].pop("needsAccess"), "needsAccess"),
        ]
        for mutate, expected_message in mutations:
            with self.subTest(expected_message=expected_message):
                data = sample_wedding()
                mutate(data)
                with self.assertRaisesRegex(SeatingInputError, expected_message):
                    read_wedding(data)


class LateRsvpTests(unittest.TestCase):
    def setUp(self):
        self.guests, self.tables = read_wedding(sample_wedding())
        self.assignments = generate_plan(self.guests, self.tables)["assignments"]

    def test_available_seat_requires_no_move(self):
        proposal = preview_rsvp(self.guests, self.tables, self.assignments, Guest("late", "Ravi", False, False))
        self.assertEqual(proposal["status"], "ready")
        self.assertEqual(proposal["guestTableId"], "D")
        self.assertIsNone(proposal["move"])
        self.assertEqual(proposal["plan"]["assignments"], {**self.assignments, "late": "D"})

    def test_accessible_seat_freed_by_one_move_without_changing_original_plan(self):
        proposal = preview_rsvp(self.guests, self.tables, self.assignments, Guest("late", "Ravi", True, True))
        self.assertEqual(proposal["move"], {"guestId": "g06", "fromTableId": "A", "toTableId": "D"})
        self.assertEqual(proposal["plan"]["assignments"]["late"], "A")
        self.assertEqual(proposal["plan"]["warmthUnmet"], 1)
        self.assertEqual(proposal["plan"]["seatedCount"], 21)
        self.assertEqual(self.assignments["g06"], "A")
        self.assertNotIn("late", self.assignments)

    def test_returns_manual_review_when_no_valid_move_exists(self):
        guests = [replace(guest, needs_access=True) if guest.id == "g06" else guest for guest in self.guests]
        proposal = preview_rsvp(guests, self.tables, self.assignments, Guest("late", "Ravi", True, True))
        self.assertEqual(proposal["status"], "manual-review")
        self.assertIn("wheelchair-accessible", proposal["reason"])
        self.assertNotIn("plan", proposal)

    def test_prefers_a_move_that_preserves_warmth(self):
        tables = [Table("a", "Marigold", 2, True, True), Table("b", "Rose", 2, False, False)]
        guests = [Guest("warm", "Riya", False, True), Guest("flexible", "Tara", False, False)]
        assignments = {"warm": "a", "flexible": "a"}
        proposal = preview_rsvp(guests, tables, assignments, Guest("late", "Ravi", True, True))
        self.assertEqual(proposal["move"]["guestId"], "flexible")
        self.assertEqual(proposal["plan"]["warmthUnmet"], 0)

    def test_rejects_invalid_current_assignments_or_duplicate_rsvp(self):
        guest = Guest("late", "Ravi", False, False)
        cases = [
            ({**self.assignments, "g01": "D"}, guest, "wheelchair access"),
            ({**self.assignments, "g20": "A"}, guest, "capacity"),
            ({**self.assignments, "g20": "Z"}, guest, "unknown guest or table"),
            (self.assignments, replace(guest, id="g01"), "unique ID"),
        ]
        for assignments, new_guest, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(SeatingInputError, message):
                preview_rsvp(self.guests, self.tables, assignments, new_guest)
