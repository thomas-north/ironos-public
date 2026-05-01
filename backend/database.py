"""
Database Models and Configuration

SQLModel-based database layer for IronOS.
All workout data, user profiles, and exercise logs are stored locally in SQLite.
"""

from datetime import date as DateType, datetime
from typing import Optional, List
from enum import Enum
import json

from sqlmodel import Field, SQLModel, create_engine, Session


# ============================================================================
# Enums for v2.0 - Diverse Athlete Support
# ============================================================================

class GoalType(str, Enum):
    """Primary training goal"""
    STRENGTH = "strength"
    HYPERTROPHY = "hypertrophy"
    ENDURANCE = "endurance"
    HYBRID = "hybrid"
    SPORT_PERFORMANCE = "sport_performance"
    WEIGHT_LOSS = "weight_loss"
    GENERAL = "general"


class ExperienceLevel(str, Enum):
    """Athlete experience level"""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    ELITE = "elite"


class SeasonPhase(str, Enum):
    """Training season phase"""
    OFF_SEASON = "off_season"
    PRE_SEASON = "pre_season"
    IN_SEASON = "in_season"
    POST_SEASON = "post_season"
    GENERAL = "general"


class TrackingType(str, Enum):
    """Exercise tracking modality"""
    WEIGHT_REPS = "weight_reps"  # Standard lifting (e.g., Bench Press)
    REPS_ONLY = "reps_only"  # Plyometrics, Calisthenics (e.g., Jump Squats, Pull-ups)
    DURATION = "duration"  # Isometrics, Planks (e.g., 60s plank)
    DISTANCE_DURATION = "distance_duration"  # Running, Cycling (e.g., 5k run in 25min)
    DISTANCE_ONLY = "distance_only"  # Sprints where time isn't measured (e.g., 100m sprint)


class WorkoutStatus(str, Enum):
    """Status of a workout session"""
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"


# Database Models
class User(SQLModel, table=True):
    """
    User Profile

    Stores user bio and equipment list, which forms the basis of the AI's system prompt.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    age: Optional[int] = None
    weight_kg: Optional[float] = None

    # v2.0: Athletic Context Fields
    goal_type: GoalType = Field(default=GoalType.GENERAL)
    experience_level: ExperienceLevel = Field(default=ExperienceLevel.BEGINNER)
    season_phase: SeasonPhase = Field(default=SeasonPhase.GENERAL)
    equipment_profile: str = Field(default="[]")  # JSON array of equipment tags (e.g., ["gym_full", "treadmill"])

    # v2.0: Athlete DNA (1-5 scale)
    upper_push_level: int = Field(default=1, ge=1, le=5)
    upper_pull_level: int = Field(default=1, ge=1, le=5)
    squat_level: int = Field(default=1, ge=1, le=5)
    hinge_level: int = Field(default=1, ge=1, le=5)
    aerobic_level: int = Field(default=1, ge=1, le=5)
    anaerobic_level: int = Field(default=1, ge=1, le=5)

    # JSON fields for flexible data storage
    equipment_list: str = Field(default="[]")  # JSON array of available equipment
    goals: str = Field(default="{}")  # JSON object with fitness goals
    injuries: str = Field(default="[]")  # JSON array of injuries/limitations

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    def get_equipment_list(self) -> List[str]:
        """Parse equipment_list JSON"""
        return json.loads(self.equipment_list)

    def set_equipment_list(self, equipment: List[str]):
        """Set equipment_list as JSON"""
        self.equipment_list = json.dumps(equipment)

    def get_goals(self) -> dict:
        """Parse goals JSON"""
        return json.loads(self.goals)

    def set_goals(self, goals: dict):
        """Set goals as JSON"""
        self.goals = json.dumps(goals)

    def get_injuries(self) -> List[str]:
        """Parse injuries JSON"""
        return json.loads(self.injuries)

    def set_injuries(self, injuries: List[str]):
        """Set injuries as JSON"""
        self.injuries = json.dumps(injuries)

    def get_equipment_profile(self) -> List[str]:
        """Parse equipment_profile JSON"""
        return json.loads(self.equipment_profile)

    def set_equipment_profile(self, profile: List[str]):
        """Set equipment_profile as JSON"""
        self.equipment_profile = json.dumps(profile)


class TrainingBlock(SQLModel, table=True):
    """
    Training Block

    Represents a training phase or season (e.g., "Off-Season Strength", "Marathon Prep").
    One User has many TrainingBlocks, One TrainingBlock has many WorkoutSessions.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)

    name: str = Field(index=True)  # e.g., "Off-Season Strength", "Marathon Prep"
    start_date: DateType = Field(index=True)
    end_date: Optional[DateType] = None  # None means ongoing/open-ended

    goal_type: GoalType = Field(default=GoalType.GENERAL)
    season_phase: SeasonPhase = Field(default=SeasonPhase.GENERAL)

    created_at: datetime = Field(default_factory=datetime.utcnow)


class WorkoutSession(SQLModel, table=True):
    """
    Workout Session

    Represents a single workout on a specific date.
    Contains the AI-generated workout plan and completion status.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    block_id: Optional[int] = Field(default=None, foreign_key="trainingblock.id", index=True)

    date: DateType = Field(index=True)
    status: WorkoutStatus = Field(default=WorkoutStatus.PLANNED)

    # v2.0: Time-aware workout tracking
    total_est_duration: int = Field(default=0)  # Estimated total workout duration in seconds
    actual_duration: Optional[int] = None  # Actual workout duration in seconds

    # AI-generated content
    workout_plan: str = Field(default="{}")  # JSON object with the full workout plan
    split_name: Optional[str] = None  # e.g., "Push Day", "Pull Day", "Legs"

    # Completion tracking
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # AI-generated summary post-workout
    ai_summary: Optional[str] = None

    created_at: datetime = Field(default_factory=datetime.utcnow)

    def get_workout_plan(self) -> dict:
        """Parse workout_plan JSON"""
        return json.loads(self.workout_plan)

    def set_workout_plan(self, plan: dict):
        """Set workout_plan as JSON"""
        self.workout_plan = json.dumps(plan)


class Exercise(SQLModel, table=True):
    """
    Exercise (Planned)

    Represents a planned exercise within a workout session.
    Supports diverse tracking types: weight/reps, duration, distance, etc.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="workoutsession.id", index=True)

    exercise_name: str = Field(index=True)
    tracking_type: TrackingType = Field(default=TrackingType.WEIGHT_REPS)
    order_index: int = Field(default=0)  # Order in the workout (0, 1, 2, ...)

    # Planned targets (which fields are used depends on tracking_type)
    sets: int = Field(default=3)
    target_reps: Optional[int] = None  # For WEIGHT_REPS, REPS_ONLY
    target_weight_kg: Optional[float] = None  # For WEIGHT_REPS
    target_duration_seconds: Optional[int] = None  # For DURATION, DISTANCE_DURATION
    target_distance_meters: Optional[float] = None  # For DISTANCE_DURATION, DISTANCE_ONLY

    # Coaching and time management
    instruction: Optional[str] = None  # e.g., "Explosive concentric, controlled eccentric"
    est_duration_seconds: int = Field(default=60)  # Estimated time per set
    default_rest_seconds: int = Field(default=90)  # Recommended rest between sets

    created_at: datetime = Field(default_factory=datetime.utcnow)


class ExerciseLog(SQLModel, table=True):
    """
    Exercise Log

    Individual exercise sets within a workout session.
    Records the actual performance data (weight, reps, RPE).
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="workoutsession.id", index=True)

    # Exercise details
    exercise_name: str = Field(index=True)
    set_number: int  # 1, 2, 3, etc.

    # Performance data
    weight_kg: Optional[float] = None
    reps: Optional[int] = None
    rpe: Optional[int] = None  # Rate of Perceived Exertion (1-10)

    # Time tracking
    rest_duration_seconds: Optional[int] = None  # Actual rest taken
    recommended_rest_seconds: Optional[int] = None  # AI-recommended rest

    # AI feedback
    ai_notes: Optional[str] = None  # e.g., "Good progression from last week!"

    logged_at: datetime = Field(default_factory=datetime.utcnow)


# Database Engine and Session Management
class DatabaseManager:
    """Manages database connection and initialization"""

    def __init__(self, database_url: str = "sqlite:///ironos.db"):
        self.database_url = database_url
        self.engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False},  # Needed for SQLite
            echo=False  # Set to True for SQL query logging
        )

    def create_db_and_tables(self):
        """Create all tables in the database"""
        SQLModel.metadata.create_all(self.engine)

    def get_session(self) -> Session:
        """Get a database session"""
        return Session(self.engine)


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def init_database(database_url: str = "sqlite:///ironos.db"):
    """
    Initialize the database and create tables.
    Should be called once at application startup.
    """
    global _db_manager
    _db_manager = DatabaseManager(database_url)
    _db_manager.create_db_and_tables()
    return _db_manager


def get_db_session() -> Session:
    """
    Get a database session for queries.
    This is a dependency that can be injected into FastAPI endpoints.
    """
    if _db_manager is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    return _db_manager.get_session()


# CRUD Helper Functions
def create_user(
    session: Session,
    name: str,
    age: Optional[int] = None,
    weight_kg: Optional[float] = None,
    goal_type: Optional[GoalType] = None,
    experience_level: Optional[ExperienceLevel] = None,
    season_phase: Optional[SeasonPhase] = None,
    equipment_profile: Optional[List[str]] = None,
    upper_push_level: int = 1,
    upper_pull_level: int = 1,
    squat_level: int = 1,
    hinge_level: int = 1,
    aerobic_level: int = 1,
    anaerobic_level: int = 1,
    equipment: Optional[List[str]] = None,
    goals: Optional[dict] = None,
    injuries: Optional[List[str]] = None
) -> User:
    """Create a new user"""
    user = User(
        name=name,
        age=age,
        weight_kg=weight_kg,
        goal_type=goal_type or GoalType.GENERAL,
        experience_level=experience_level or ExperienceLevel.BEGINNER,
        season_phase=season_phase or SeasonPhase.GENERAL,
        upper_push_level=upper_push_level,
        upper_pull_level=upper_pull_level,
        squat_level=squat_level,
        hinge_level=hinge_level,
        aerobic_level=aerobic_level,
        anaerobic_level=anaerobic_level,
    )

    if equipment_profile:
        user.set_equipment_profile(equipment_profile)
    if equipment:
        user.set_equipment_list(equipment)
    if goals:
        user.set_goals(goals)
    if injuries:
        user.set_injuries(injuries)

    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def get_user_by_id(session: Session, user_id: int) -> Optional[User]:
    """Get user by ID"""
    return session.get(User, user_id)


def get_workout_session(
    session: Session,
    user_id: int,
    workout_date: DateType
) -> Optional[WorkoutSession]:
    """Get workout session for a specific user and date"""
    from sqlmodel import select

    statement = select(WorkoutSession).where(
        WorkoutSession.user_id == user_id,
        WorkoutSession.date == workout_date
    )
    return session.exec(statement).first()


def get_recent_workouts(
    session: Session,
    user_id: int,
    limit: int = 10
) -> List[WorkoutSession]:
    """Get recent completed workouts for a user"""
    from sqlmodel import select, desc

    statement = (
        select(WorkoutSession)
        .where(
            WorkoutSession.user_id == user_id,
            WorkoutSession.status == WorkoutStatus.COMPLETED
        )
        .order_by(desc(WorkoutSession.date))
        .limit(limit)
    )
    return list(session.exec(statement).all())


def log_exercise_set(
    session: Session,
    session_id: int,
    exercise_name: str,
    set_number: int,
    weight_kg: Optional[float] = None,
    reps: Optional[int] = None,
    rpe: Optional[int] = None
) -> ExerciseLog:
    """Log a single exercise set"""
    exercise_log = ExerciseLog(
        session_id=session_id,
        exercise_name=exercise_name,
        set_number=set_number,
        weight_kg=weight_kg,
        reps=reps,
        rpe=rpe
    )

    session.add(exercise_log)
    session.commit()
    session.refresh(exercise_log)
    return exercise_log


# v2.0: TrainingBlock CRUD Functions
def get_or_create_default_block(
    session: Session,
    user_id: int,
    start_date: DateType
) -> TrainingBlock:
    """
    Get or create a default 'General Training' block for a user.

    This is called during onboarding or when generating a workout without an active block.
    """
    from sqlmodel import select

    # Check if a default block already exists (ongoing with no end_date)
    statement = select(TrainingBlock).where(
        TrainingBlock.user_id == user_id,
        TrainingBlock.name == "General Training",
        TrainingBlock.end_date == None
    )
    existing_block = session.exec(statement).first()

    if existing_block:
        return existing_block

    # Create new default block
    default_block = TrainingBlock(
        user_id=user_id,
        name="General Training",
        start_date=start_date,
        end_date=None,  # Ongoing
        goal_type=GoalType.GENERAL,
        season_phase=SeasonPhase.GENERAL
    )

    session.add(default_block)
    session.commit()
    session.refresh(default_block)
    return default_block


def get_active_block(
    session: Session,
    user_id: int,
    target_date: DateType
) -> Optional[TrainingBlock]:
    """
    Get the active training block for a user on a specific date.

    Returns the block where start_date <= target_date and (end_date is None or end_date >= target_date).
    """
    from sqlmodel import select, or_

    statement = select(TrainingBlock).where(
        TrainingBlock.user_id == user_id,
        TrainingBlock.start_date <= target_date,
        or_(
            TrainingBlock.end_date == None,
            TrainingBlock.end_date >= target_date
        )
    ).order_by(TrainingBlock.start_date.desc())

    return session.exec(statement).first()
