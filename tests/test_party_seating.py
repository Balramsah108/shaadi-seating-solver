import json
import unittest
from pathlib import Path

from party_seating import preview_family
from seating import Guest, Table, generate_plan, read_wedding, validate_assignments


class FamilySeatingTests(unittest.TestCase):
    def test_reseating_preserves_the_separation_rule_and_previously_confirmed_family(self):
        tables = [Table("A", "A", 3, True, True), Table("B", "B", 3, False, False),
                  Table("C", "C", 3, False, False)]
        guests = [Guest("uncle-a", "Mahesh", False, False), Guest("uncle-b", "Suresh", False, False),
                  Guest("confirmed-a", "Riya", False, False), Guest("confirmed-b", "Arjun", False, False)]
        family = [Guest("late-a", "Ravi", True, False), Guest("late-b", "Aditi", False, False)]
        pair = ("uncle-a", "uncle-b")
        fixed = {"confirmed-a", "confirmed-b"}
        before = {"uncle-a": "A", "uncle-b": "B", "confirmed-a": "A", "confirmed-b": "A"}

        plan = preview_family(guests, tables, before, family, pair, fixed=fixed)
        self.assertEqual(plan["status"], "manual-review")
        available = preview_family(guests, tables, before, family, pair)["options"][0]["plan"]
        validate_assignments([*guests, *family], tables, available["assignments"], pair)

    def test_sample_compares_four_guests_together_at_a_cool_or_warm_table(self):
        sample = Path(__file__).resolve().parents[1] / "sample-wedding.json"
        guests, tables = read_wedding(json.loads(sample.read_text(encoding="utf-8")))
        before = generate_plan(guests, tables)["assignments"]
        family = [Guest(f"family-{index}", "Khanna", False, index == 0) for index in range(4)]

        result = preview_family(guests, tables, before, family)
        self.assertEqual(result["status"], "ready")
        fewest, warm = result["options"]
        self.assertEqual(fewest["guestTableId"], "D")
        self.assertEqual(fewest["moves"], [])
        self.assertEqual(fewest["familyWarmthUnmet"], 1)
        self.assertEqual(len(warm["moves"]), 4)
        self.assertEqual(warm["familyWarmthUnmet"], 0)
        self.assertEqual(len(before), 20)
        for option in result["options"]:
            after = option["plan"]["assignments"]
            self.assertEqual(option["plan"]["seatedCount"], 24)
            self.assertEqual({after[guest.id] for guest in family}, {option["guestTableId"]})
            validate_assignments([*guests, *family], tables, after)

    def test_reassigns_two_existing_guests_when_access_requires_a_chain(self):
        tables = [Table("A", "A", 2, True, True), Table("B", "B", 1, True, False), Table("C", "C", 1, False, False)]
        guests = [Guest("access", "Asha", True, True), Guest("flexible", "Riya", False, False)]
        family = [Guest("new1", "Ravi", True, False), Guest("new2", "Aditi", False, False)]
        before = {"access": "A", "flexible": "B"}

        proposal = preview_family(guests, tables, before, family)["options"][0]
        self.assertEqual(proposal["plan"]["assignments"], {"access": "B", "flexible": "C", "new1": "A", "new2": "A"})
        self.assertEqual(len(proposal["moves"]), 2)

    def test_preserves_existing_access_when_group_cannot_fit_together(self):
        tables = [Table("A", "A", 2, True, True), Table("B", "B", 2, False, False)]
        guests = [Guest("access", "Asha", True, False)]
        family = [Guest("new1", "Ravi", True, False), Guest("new2", "Aditi", False, False)]

        result = preview_family(guests, tables, {"access": "A"}, family)
        self.assertEqual(result["status"], "manual-review")
        self.assertIn("wheelchair access", result["reason"])

    def test_reports_how_many_seats_remain_when_full_family_cannot_fit(self):
        tables = [Table("A", "A", 2, True, True)]
        guests = [Guest("first", "Asha", False, False)]
        family = [Guest("new1", "Ravi", False, False), Guest("new2", "Aditi", False, False)]

        result = preview_family(guests, tables, {"first": "A"}, family)
        self.assertEqual(result["status"], "manual-review")
        self.assertIn("only 1 seat remains", result["reason"])
