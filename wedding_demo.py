"""Fictional 400-guest winter wedding with scarce warm seats."""

from itertools import product


def winter_wedding():
    first_names = (
        "Asha", "Aditi", "Arjun", "Dev", "Diya", "Ira", "Ishaan", "Kabir", "Leela", "Meera",
        "Naina", "Neel", "Om", "Pooja", "Priya", "Ravi", "Riya", "Rohan", "Tara", "Varun",
    )
    surnames = (
        "Anand", "Bhat", "Chandra", "Desai", "Gupta", "Iyer", "Jain", "Joshi", "Kapoor", "Kaur",
        "Malhotra", "Mehta", "Nair", "Patel", "Rao", "Sen", "Sethi", "Shah", "Sharma", "Sood",
    )
    guests = [
        {
            "id": f"guest-{number:03d}",
            "name": f"{first} {last}",
            "needsAccess": number <= 24,
            "needsWarmth": number % 10 == 1,
            "prefersWarmth": number <= 340 or number % 10 == 1,
        }
        for number, (last, first) in enumerate(product(surnames, first_names), start=1)
    ]
    for index, name in [(64, "Uncle Mahesh"), (65, "Uncle Suresh")]:
        guests[index]["name"] = name
    tables = [
        {
            "id": f"{number:02d}",
            "name": (f"Heated Hall {number:02d}" if number <= 26 else f"Courtyard {number - 26:02d}"),
            "capacity": 10,
            "accessible": number in (1, 2, 3, 4, 27, 28),
            "warm": number <= 26,
        }
        for number in range(1, 42)
    ]
    return {"guests": guests, "tables": tables, "keepApart": [guests[64]["id"], guests[65]["id"]]}
