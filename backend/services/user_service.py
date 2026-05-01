"""
User Service

Handles lifecycle updates to user training blocks without deleting history.
"""

from datetime import date
from typing import Optional

from sqlmodel import Session, select

from backend.database import TrainingBlock, User, GoalType, SeasonPhase


def _format_block_name(goal_type: GoalType, season_phase: SeasonPhase) -> str:
    goal_label = goal_type.value.replace("_", " ").title()
    phase_label = season_phase.value.replace("_", " ").title()
    if season_phase == SeasonPhase.GENERAL:
        return f"{goal_label} Block"
    return f"{phase_label} {goal_label}"


def _get_active_block(session: Session, user_id: int, today: date) -> Optional[TrainingBlock]:
    statement = select(TrainingBlock).where(
        TrainingBlock.user_id == user_id,
        TrainingBlock.start_date <= today,
        TrainingBlock.end_date == None
    ).order_by(TrainingBlock.start_date.desc())
    return session.exec(statement).first()


def start_new_training_block(
    session: Session,
    user_id: int,
    new_goal: GoalType,
    new_phase: SeasonPhase
) -> TrainingBlock:
    """
    Close the current training block and start a new one without deleting history.
    """
    today = date.today()

    user = session.get(User, user_id)
    if not user:
        raise ValueError("User not found")

    active_block = _get_active_block(session, user_id, today)
    if active_block:
        active_block.end_date = today
        session.add(active_block)

    new_block = TrainingBlock(
        user_id=user_id,
        name=_format_block_name(new_goal, new_phase),
        start_date=today,
        end_date=None,
        goal_type=new_goal,
        season_phase=new_phase
    )
    session.add(new_block)

    user.goal_type = new_goal
    user.season_phase = new_phase
    session.add(user)

    session.commit()
    session.refresh(user)
    session.refresh(new_block)

    return new_block
