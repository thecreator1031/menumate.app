from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from config import (
    CURRENT_WEEK,
    VOTING_WEEK,
    STAPLE_WEEK,
    TODAY,
    DEFAULT_VOTING_WINDOW_HOURS,
)
from models import Student, MenuItem, Vote, CheckIn, WasteLog, Feedback, VotingWindow


def seed_data(db: Session) -> None:
    """Populate the database with demo data if it's empty."""
    if db.query(Student).first():
        return  # already seeded

    # ---------------- Students ----------------
    students = [
        Student(id="S1001", name="Aanya Sharma", role="student", dietary_pref="veg"),
        Student(id="S1002", name="Rohan Mehta", role="student", dietary_pref="non_veg"),
        Student(id="S1003", name="Kabir Singh", role="student", dietary_pref="jain"),
        Student(id="S1004", name="Priya Nair", role="student", dietary_pref="veg"),
        Student(id="S1005", name="Arjun Rao", role="student", dietary_pref="non_veg"),
        Student(id="S1006", name="Diya Patel", role="student", dietary_pref="jain"),
        Student(id="ADMIN1", name="Mess Admin", role="admin", dietary_pref="veg"),
    ]
    db.add_all(students)
    db.commit()

    # ---------------- Daily staples (always available, not voted on) ----------------
    staples = [
        MenuItem(name="Steamed Rice", description="Soft steamed white rice", category="staple", dietary_tag="veg", cost_weight=0.4, week=STAPLE_WEEK, status="served", is_staple=True),
        MenuItem(name="Tawa Roti", description="Whole-wheat flatbread, made fresh", category="staple", dietary_tag="veg", cost_weight=0.3, week=STAPLE_WEEK, status="served", is_staple=True),
        MenuItem(name="Plain Dal", description="Everyday yellow lentil dal", category="staple", dietary_tag="veg", cost_weight=0.5, week=STAPLE_WEEK, status="served", is_staple=True),
        MenuItem(name="Curd", description="Fresh set curd / dahi", category="staple", dietary_tag="veg", cost_weight=0.3, week=STAPLE_WEEK, status="served", is_staple=True),
    ]
    db.add_all(staples)
    db.commit()

    # ---------------- Week 1 (being served) ----------------
    served_items = [
        MenuItem(name="Masala Khichdi", description="Comfort rice and lentil porridge", category="breakfast", dietary_tag="jain", cost_weight=0.6, week=CURRENT_WEEK, status="served"),
        MenuItem(name="Paneer Butter Masala", description="Creamy tomato paneer curry", category="lunch", dietary_tag="veg", cost_weight=1.2, week=CURRENT_WEEK, status="served", is_locked=True),
        MenuItem(name="Chicken Curry", description="Classic spiced chicken curry", category="lunch", dietary_tag="non_veg", cost_weight=1.8, week=CURRENT_WEEK, status="served"),
        MenuItem(name="Dal Tadka", description="Yellow lentils with tempered spices", category="lunch", dietary_tag="veg", cost_weight=0.8, week=CURRENT_WEEK, status="served"),
        MenuItem(name="Vegetable Cutlet", description="Crisp pan-fried veggie patties", category="snacks", dietary_tag="veg", cost_weight=0.5, week=CURRENT_WEEK, status="served"),
        MenuItem(name="Veg Pulao", description="Fragrant rice with mixed vegetables", category="dinner", dietary_tag="jain", cost_weight=1.0, week=CURRENT_WEEK, status="served"),
        MenuItem(name="Egg Curry", description="Boiled eggs in a spiced gravy", category="dinner", dietary_tag="non_veg", cost_weight=1.3, week=CURRENT_WEEK, status="served"),
        MenuItem(name="Semiya Payasam", description="Sweet vermicelli milk pudding", category="dessert", dietary_tag="veg", cost_weight=0.6, week=CURRENT_WEEK, status="served"),
    ]
    db.add_all(served_items)
    db.commit()

    # ---------------- Week 2 (voting now) ----------------
    candidate_items = [
        MenuItem(name="Masala Dosa", description="Crisp rice crepe with potato filling", category="breakfast", dietary_tag="veg", cost_weight=0.9, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Poha", description="Flattened rice with peanuts and curry leaves", category="breakfast", dietary_tag="veg", cost_weight=0.6, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Rajma Chawal", description="Kidney bean curry with steamed rice", category="lunch", dietary_tag="veg", cost_weight=1.0, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Mutton Curry", description="Slow-cooked mutton in rich masala", category="lunch", dietary_tag="non_veg", cost_weight=2.2, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Jain Pulao", description="No onion-garlic vegetable pulao", category="lunch", dietary_tag="jain", cost_weight=0.9, week=VOTING_WEEK, status="candidate", is_locked=True),
        MenuItem(name="Samosa", description="Crispy fried pastry with spiced potato filling", category="snacks", dietary_tag="veg", cost_weight=0.5, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Sprouts Chaat", description="Tangy sprouted moong salad", category="snacks", dietary_tag="jain", cost_weight=0.4, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Fish Curry", description="Coastal-style fish in coconut gravy", category="dinner", dietary_tag="non_veg", cost_weight=1.9, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Paneer Tikka", description="Char-grilled marinated paneer skewers", category="dinner", dietary_tag="veg", cost_weight=1.4, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Aloo Gobi", description="Potato and cauliflower stir-fry", category="dinner", dietary_tag="jain", cost_weight=0.7, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Gulab Jamun", description="Warm syrup-soaked milk dumplings", category="dessert", dietary_tag="veg", cost_weight=0.6, week=VOTING_WEEK, status="candidate"),
        MenuItem(name="Fruit Custard", description="Chilled custard with seasonal fruit", category="dessert", dietary_tag="jain", cost_weight=0.5, week=VOTING_WEEK, status="candidate"),
    ]
    db.add_all(candidate_items)
    db.commit()

    # ---------------- Seed votes for week 2 (likes, from S1002-S1006) ----------------
    candidates_by_name = {item.name: item for item in candidate_items}

    seed_votes = [
        ("S1002", "Masala Dosa"),
        ("S1002", "Mutton Curry"),
        ("S1002", "Samosa"),
        ("S1002", "Fish Curry"),
        ("S1002", "Gulab Jamun"),
        ("S1003", "Masala Dosa"),
        ("S1003", "Jain Pulao"),
        ("S1003", "Sprouts Chaat"),
        ("S1003", "Aloo Gobi"),
        ("S1003", "Gulab Jamun"),
        ("S1004", "Masala Dosa"),
        ("S1004", "Rajma Chawal"),
        ("S1004", "Samosa"),
        ("S1004", "Paneer Tikka"),
        ("S1004", "Gulab Jamun"),
        ("S1004", "Fruit Custard"),
        ("S1005", "Poha"),
        ("S1005", "Rajma Chawal"),
        ("S1005", "Mutton Curry"),
        ("S1005", "Samosa"),
        ("S1005", "Fish Curry"),
        ("S1005", "Gulab Jamun"),
        ("S1006", "Jain Pulao"),
        ("S1006", "Aloo Gobi"),
        ("S1006", "Samosa"),
        ("S1006", "Fruit Custard"),
        ("S1006", "Gulab Jamun"),
    ]
    for student_id, item_name in seed_votes:
        db.add(Vote(student_id=student_id, menu_item_id=candidates_by_name[item_name].id, week=VOTING_WEEK))
    db.commit()

    # ---------------- Seed check-ins & ratings for week 1 ----------------
    served_by_name = {item.name: item for item in served_items}

    # Each tuple: (student_id, item_name, days_ago, rating, waste_flag)
    seed_checkins = [
        ("S1001", "Paneer Butter Masala", 1, 5, False),
        ("S1001", "Dal Tadka", 0, 4, False),
        ("S1001", "Vegetable Cutlet", 0, 4, False),
        ("S1002", "Chicken Curry", 1, 5, False),
        ("S1002", "Egg Curry", 0, 3, True),
        ("S1003", "Veg Pulao", 1, 4, False),
        ("S1003", "Masala Khichdi", 0, 4, False),
        ("S1003", "Semiya Payasam", 0, 5, False),
        ("S1004", "Paneer Butter Masala", 1, 5, False),
        ("S1004", "Dal Tadka", 0, 2, True),
        ("S1005", "Chicken Curry", 1, 5, False),
        ("S1005", "Egg Curry", 0, 4, False),
        ("S1006", "Veg Pulao", 1, 3, True),
        ("S1006", "Masala Khichdi", 0, 5, False),
        ("S1002", "Paneer Butter Masala", 1, 4, False),
        ("S1004", "Chicken Curry", 1, 3, False),
    ]
    for student_id, item_name, days_ago, rating, waste_flag in seed_checkins:
        db.add(
            CheckIn(
                student_id=student_id,
                menu_item_id=served_by_name[item_name].id,
                date=TODAY - timedelta(days=days_ago),
                rating=rating,
                waste_flag=waste_flag,
            )
        )
    db.commit()

    # ---------------- Seed waste logs for week 1 ----------------
    seed_waste = [
        (0, 2.0, "Dinner leftovers — Veg Pulao"),
        (1, 3.2, "Lunch leftovers — Paneer Butter Masala"),
        (2, 1.5, "Breakfast — Masala Khichdi"),
        (3, 2.8, "Lunch — Dal Tadka"),
        (4, 2.0, "Snacks — Vegetable Cutlet"),
        (5, 3.5, "Dinner — Egg Curry"),
    ]
    for days_ago, amount_kg, notes in seed_waste:
        db.add(
            WasteLog(
                date=TODAY - timedelta(days=days_ago),
                week=CURRENT_WEEK,
                amount_kg=amount_kg,
                notes=notes,
            )
        )
    db.commit()

    # ---------------- Seed feedback ----------------
    seed_feedback = [
        ("S1001", "Loved the paneer butter masala, please bring it back next month!", 2),
        ("S1004", "The dal was a bit too watery on Tuesday.", 1),
        ("S1006", "Could we get more Jain options at dinner? Aloo Gobi looks great for next week.", 0),
    ]
    for student_id, text, days_ago in seed_feedback:
        db.add(
            Feedback(
                student_id=student_id,
                text=text,
                created_at=datetime.utcnow() - timedelta(days=days_ago),
            )
        )
    db.commit()

    # ---------------- Voting window ----------------
    db.add(
        VotingWindow(
            id=1,
            week=VOTING_WEEK,
            closes_at=datetime.utcnow() + timedelta(hours=DEFAULT_VOTING_WINDOW_HOURS),
        )
    )
    db.commit()
