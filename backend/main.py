from datetime import date, datetime, timedelta
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

import models
import schemas
from config import (
    CURRENT_WEEK,
    VOTING_WEEK,
    STAPLE_WEEK,
    TODAY,
    BASELINE_WASTE_KG,
    COST_PER_KG,
)
from database import Base, SessionLocal, engine, get_db
from seed import seed_data

Base.metadata.create_all(bind=engine)

with SessionLocal() as db:
    seed_data(db)

app = FastAPI(title="MenuMate API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def health():
    return {"status": "ok", "service": "menumate-api"}


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
@app.post("/api/auth/login", response_model=schemas.StudentOut)
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    student = db.get(models.Student, payload.student_id.strip().upper())
    if not student:
        raise HTTPException(status_code=404, detail="Unknown ID. Try S1001-S1006 or ADMIN1.")
    return student


# ---------------------------------------------------------------------------
# Menu
# ---------------------------------------------------------------------------
@app.get("/api/menu", response_model=List[schemas.MenuItemOut])
def get_menu(week: Optional[int] = None, category: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(models.MenuItem)
    if week is not None:
        query = query.filter(models.MenuItem.week == week)
    if category is not None:
        query = query.filter(models.MenuItem.category == category)
    return query.order_by(models.MenuItem.category, models.MenuItem.name).all()


@app.get("/api/staples", response_model=List[schemas.MenuItemOut])
def get_staples(db: Session = Depends(get_db)):
    return (
        db.query(models.MenuItem)
        .filter(models.MenuItem.is_staple.is_(True))
        .order_by(models.MenuItem.name)
        .all()
    )


# ---------------------------------------------------------------------------
# Voting window
# ---------------------------------------------------------------------------
def _get_or_create_window(db: Session, week: int) -> models.VotingWindow:
    window = db.get(models.VotingWindow, 1)
    if not window:
        window = models.VotingWindow(id=1, week=week, closes_at=datetime.utcnow() + timedelta(hours=18))
        db.add(window)
        db.commit()
        db.refresh(window)
    return window


@app.get("/api/voting-window", response_model=schemas.VotingWindowOut)
def get_voting_window(week: int = VOTING_WEEK, db: Session = Depends(get_db)):
    window = _get_or_create_window(db, week)
    return schemas.VotingWindowOut(week=window.week, closes_at=window.closes_at)


@app.patch("/api/admin/voting-window", response_model=schemas.VotingWindowOut)
def update_voting_window(payload: schemas.VotingWindowUpdate, db: Session = Depends(get_db)):
    window = _get_or_create_window(db, VOTING_WEEK)
    if payload.close_now:
        window.closes_at = datetime.utcnow()
    elif payload.extend_hours is not None:
        base = window.closes_at if window.closes_at > datetime.utcnow() else datetime.utcnow()
        window.closes_at = base + timedelta(hours=payload.extend_hours)
    db.commit()
    db.refresh(window)
    return schemas.VotingWindowOut(week=window.week, closes_at=window.closes_at)


# ---------------------------------------------------------------------------
# Voting
# ---------------------------------------------------------------------------
@app.get("/api/votes/{student_id}", response_model=schemas.VoteStatusOut)
def get_vote_status(student_id: str, week: int = VOTING_WEEK, db: Session = Depends(get_db)):
    student = db.get(models.Student, student_id.upper())
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    items = (
        db.query(models.MenuItem)
        .filter(models.MenuItem.week == week)
        .order_by(models.MenuItem.category, models.MenuItem.name)
        .all()
    )

    staples = (
        db.query(models.MenuItem)
        .filter(models.MenuItem.is_staple.is_(True))
        .order_by(models.MenuItem.name)
        .all()
    )

    # Aggregate vote totals across all students
    totals = dict(
        db.query(models.Vote.menu_item_id, func.count(models.Vote.id))
        .filter(models.Vote.week == week)
        .group_by(models.Vote.menu_item_id)
        .all()
    )

    # This student's own votes
    mine = {
        mid
        for (mid,) in db.query(models.Vote.menu_item_id)
        .filter(models.Vote.week == week, models.Vote.student_id == student.id)
        .all()
    }

    total_participants = (
        db.query(func.count(func.distinct(models.Vote.student_id)))
        .filter(models.Vote.week == week)
        .scalar()
        or 0
    )
    total_students = (
        db.query(func.count(models.Student.id)).filter(models.Student.role == "student").scalar() or 0
    )

    out_items = [
        schemas.MenuItemWithVotes(
            id=item.id,
            name=item.name,
            description=item.description,
            category=item.category,
            dietary_tag=item.dietary_tag,
            cost_weight=item.cost_weight,
            week=item.week,
            status=item.status,
            is_locked=item.is_locked,
            is_staple=item.is_staple,
            total_votes=int(totals.get(item.id, 0)),
            voted_by_me=item.id in mine,
        )
        for item in items
    ]

    window = _get_or_create_window(db, week)

    return schemas.VoteStatusOut(
        week=week,
        voting_closes_at=window.closes_at,
        total_participants=total_participants,
        total_students=total_students,
        items=out_items,
        staples=staples,
    )


@app.post("/api/votes/toggle", response_model=schemas.VoteToggleOut)
def toggle_vote(payload: schemas.VoteToggleRequest, db: Session = Depends(get_db)):
    student = db.get(models.Student, payload.student_id.upper())
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    item = db.get(models.MenuItem, payload.menu_item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")

    existing = (
        db.query(models.Vote)
        .filter(
            models.Vote.student_id == student.id,
            models.Vote.menu_item_id == item.id,
            models.Vote.week == payload.week,
        )
        .first()
    )

    if existing:
        db.delete(existing)
        voted_by_me = False
    else:
        db.add(models.Vote(student_id=student.id, menu_item_id=item.id, week=payload.week))
        voted_by_me = True

    db.commit()

    total_votes = (
        db.query(func.count(models.Vote.id))
        .filter(models.Vote.menu_item_id == item.id, models.Vote.week == payload.week)
        .scalar()
        or 0
    )

    return schemas.VoteToggleOut(menu_item_id=item.id, total_votes=int(total_votes), voted_by_me=voted_by_me)


# ---------------------------------------------------------------------------
# Leaderboard (preference analytics)
# ---------------------------------------------------------------------------
@app.get("/api/leaderboard", response_model=schemas.LeaderboardOut)
def leaderboard(week: int = VOTING_WEEK, db: Session = Depends(get_db)):
    items = (
        db.query(models.MenuItem)
        .filter(models.MenuItem.week == week, models.MenuItem.is_staple.is_(False))
        .all()
    )
    totals = dict(
        db.query(models.Vote.menu_item_id, func.count(models.Vote.id))
        .filter(models.Vote.week == week)
        .group_by(models.Vote.menu_item_id)
        .all()
    )

    entries = sorted(
        (
            schemas.LeaderboardEntry(
                id=item.id,
                name=item.name,
                category=item.category,
                dietary_tag=item.dietary_tag,
                total_votes=int(totals.get(item.id, 0)),
                is_locked=item.is_locked,
            )
            for item in items
        ),
        key=lambda e: e.total_votes,
        reverse=True,
    )

    return schemas.LeaderboardOut(week=week, entries=entries)


# ---------------------------------------------------------------------------
# Check-in & ratings
# ---------------------------------------------------------------------------
@app.post("/api/checkin", response_model=schemas.CheckInOut)
def check_in(payload: schemas.CheckInRequest, db: Session = Depends(get_db)):
    student = db.get(models.Student, payload.student_id.upper())
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    item = db.get(models.MenuItem, payload.menu_item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")

    checkin_date = payload.checkin_date or TODAY

    existing = (
        db.query(models.CheckIn)
        .filter(
            models.CheckIn.student_id == student.id,
            models.CheckIn.menu_item_id == item.id,
            models.CheckIn.date == checkin_date,
        )
        .first()
    )
    if existing:
        return existing

    record = models.CheckIn(
        student_id=student.id,
        menu_item_id=item.id,
        date=checkin_date,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@app.get("/api/checkins/{student_id}", response_model=List[schemas.CheckInOut])
def get_checkins(student_id: str, checkin_date: Optional[date] = None, db: Session = Depends(get_db)):
    query = db.query(models.CheckIn).filter(models.CheckIn.student_id == student_id.upper())
    if checkin_date is not None:
        query = query.filter(models.CheckIn.date == checkin_date)
    else:
        query = query.filter(models.CheckIn.date == TODAY)
    return query.all()


@app.post("/api/rate", response_model=schemas.CheckInOut)
def rate_meal(payload: schemas.RatingRequest, db: Session = Depends(get_db)):
    student = db.get(models.Student, payload.student_id.upper())
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if not (1 <= payload.rating <= 5):
        raise HTTPException(status_code=400, detail="Rating must be between 1 and 5")

    checkin_date = payload.checkin_date or TODAY

    record = (
        db.query(models.CheckIn)
        .filter(
            models.CheckIn.student_id == student.id,
            models.CheckIn.menu_item_id == payload.menu_item_id,
            models.CheckIn.date == checkin_date,
        )
        .first()
    )
    if not record:
        record = models.CheckIn(
            student_id=student.id,
            menu_item_id=payload.menu_item_id,
            date=checkin_date,
        )
        db.add(record)

    record.rating = payload.rating
    record.waste_flag = payload.waste_flag
    db.commit()
    db.refresh(record)
    return record


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------
@app.post("/api/feedback", response_model=schemas.FeedbackOut)
def submit_feedback(payload: schemas.FeedbackCreate, db: Session = Depends(get_db)):
    student = db.get(models.Student, payload.student_id.upper())
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Feedback text cannot be empty")

    record = models.Feedback(student_id=student.id, text=payload.text.strip(), created_at=datetime.utcnow())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@app.get("/api/admin/feedback", response_model=List[schemas.FeedbackOut])
def list_feedback(db: Session = Depends(get_db)):
    return db.query(models.Feedback).order_by(models.Feedback.created_at.desc()).limit(20).all()


# ---------------------------------------------------------------------------
# Admin: menu management
# ---------------------------------------------------------------------------
@app.post("/api/admin/menu", response_model=schemas.MenuItemOut)
def create_menu_item(payload: schemas.MenuItemCreate, db: Session = Depends(get_db)):
    item = models.MenuItem(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.patch("/api/admin/menu/{item_id}", response_model=schemas.MenuItemOut)
def update_menu_item(item_id: int, payload: schemas.MenuItemUpdate, db: Session = Depends(get_db)):
    item = db.get(models.MenuItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    if payload.is_locked is not None:
        item.is_locked = payload.is_locked
    if payload.status is not None:
        item.status = payload.status
    if payload.is_staple is not None:
        item.is_staple = payload.is_staple
    db.commit()
    db.refresh(item)
    return item


@app.delete("/api/admin/menu/{item_id}")
def delete_menu_item(item_id: int, db: Session = Depends(get_db)):
    item = db.get(models.MenuItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    db.delete(item)
    db.commit()
    return {"deleted": item_id}


# ---------------------------------------------------------------------------
# Admin: waste tracking & sustainability
# ---------------------------------------------------------------------------
@app.get("/api/admin/waste", response_model=List[schemas.WasteLogOut])
def list_waste(week: int = CURRENT_WEEK, db: Session = Depends(get_db)):
    return (
        db.query(models.WasteLog)
        .filter(models.WasteLog.week == week)
        .order_by(models.WasteLog.date.desc())
        .all()
    )


@app.post("/api/admin/waste", response_model=schemas.WasteLogOut)
def log_waste(payload: schemas.WasteLogCreate, db: Session = Depends(get_db)):
    record = models.WasteLog(
        date=payload.log_date or TODAY,
        week=payload.week or CURRENT_WEEK,
        amount_kg=payload.amount_kg,
        notes=payload.notes,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _sustainability(db: Session, week: int) -> schemas.SustainabilityOut:
    logs = (
        db.query(models.WasteLog)
        .filter(models.WasteLog.week == week)
        .order_by(models.WasteLog.date)
        .all()
    )
    total_waste_kg = sum(log.amount_kg for log in logs)
    reduction_pct = max(0.0, (BASELINE_WASTE_KG - total_waste_kg) / BASELINE_WASTE_KG * 100)
    estimated_savings = max(0.0, (BASELINE_WASTE_KG - total_waste_kg)) * COST_PER_KG

    return schemas.SustainabilityOut(
        week=week,
        total_waste_kg=round(total_waste_kg, 1),
        baseline_waste_kg=BASELINE_WASTE_KG,
        reduction_pct=round(reduction_pct, 1),
        estimated_savings=round(estimated_savings, 2),
        daily=logs,
    )


@app.get("/api/admin/sustainability", response_model=schemas.SustainabilityOut)
def sustainability(week: int = CURRENT_WEEK, db: Session = Depends(get_db)):
    return _sustainability(db, week)


# ---------------------------------------------------------------------------
# Admin: dashboard
# ---------------------------------------------------------------------------
@app.get("/api/admin/dashboard", response_model=schemas.DashboardOut)
def dashboard(
    current_week: int = CURRENT_WEEK,
    voting_week: int = VOTING_WEEK,
    db: Session = Depends(get_db),
):
    total_students = (
        db.query(func.count(models.Student.id))
        .filter(models.Student.role == "student")
        .scalar()
        or 0
    )

    served_item_ids = [
        mid
        for (mid,) in db.query(models.MenuItem.id)
        .filter(models.MenuItem.week == current_week)
        .all()
    ]

    checkins = (
        db.query(models.CheckIn)
        .filter(models.CheckIn.menu_item_id.in_(served_item_ids))
        .all()
        if served_item_ids
        else []
    )

    total_checkins = len(checkins)
    unique_checked_in = len({c.student_id for c in checkins})
    turnout_pct = (unique_checked_in / total_students * 100) if total_students else 0.0

    wasted = sum(1 for c in checkins if c.waste_flag)
    waste_pct = (wasted / total_checkins * 100) if total_checkins else 0.0

    rated = [c.rating for c in checkins if c.rating is not None]
    satisfaction_index = (sum(rated) / len(rated)) if rated else 0.0

    items_by_id = {
        item.id: item
        for item in db.query(models.MenuItem).filter(models.MenuItem.week == current_week).all()
    }
    if checkins:
        cost_per_plate = sum(items_by_id[c.menu_item_id].cost_weight for c in checkins) / total_checkins
    else:
        cost_per_plate = 0.0

    total_votes_cast = (
        db.query(func.count(models.Vote.id)).filter(models.Vote.week == voting_week).scalar() or 0
    )
    total_participants = (
        db.query(func.count(func.distinct(models.Vote.student_id)))
        .filter(models.Vote.week == voting_week)
        .scalar()
        or 0
    )

    leaderboard_data = leaderboard(week=voting_week, db=db)

    recent_feedback = list_feedback(db=db)

    return schemas.DashboardOut(
        current_week=current_week,
        voting_week=voting_week,
        total_students=total_students,
        turnout_pct=round(turnout_pct, 1),
        waste_pct=round(waste_pct, 1),
        cost_per_plate=round(cost_per_plate, 2),
        satisfaction_index=round(satisfaction_index, 2),
        total_checkins=total_checkins,
        total_votes_cast=int(total_votes_cast),
        total_participants=int(total_participants),
        leaderboard=leaderboard_data.entries[:5],
        recent_feedback=recent_feedback[:5],
        sustainability=_sustainability(db, current_week),
    )
