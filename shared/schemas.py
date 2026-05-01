"""
Shared Pydantic Schemas

API contracts between the frontend (Flet) and backend (FastAPI).
These schemas ensure type safety and validation across the client-server boundary.
"""

from datetime import date, datetime
from typing import List, Optional, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field, validator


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
    WEIGHT_REPS = "weight_reps"
    REPS_ONLY = "reps_only"
    DURATION = "duration"
    DISTANCE_DURATION = "distance_duration"
    DISTANCE_ONLY = "distance_only"


# ============================================================================
# Onboarding Schemas
# ============================================================================

class OnboardingRequest(BaseModel):
    """Request payload for user onboarding"""
    name: str = Field(..., min_length=1, max_length=100)
    age: Optional[int] = Field(None, ge=1, le=120)
    weight_kg: Optional[float] = Field(None, gt=0)

    # v2.0: Athletic context
    goal_type: GoalType = Field(default=GoalType.GENERAL)
    experience_level: ExperienceLevel = Field(default=ExperienceLevel.BEGINNER)
    season_phase: SeasonPhase = Field(default=SeasonPhase.GENERAL)
    equipment_profile: List[str] = Field(default_factory=list)  # e.g., ["gym_full", "treadmill"]

    # v2.0: Athlete DNA (1-5 scale)
    upper_push_level: int = Field(default=1, ge=1, le=5)
    upper_pull_level: int = Field(default=1, ge=1, le=5)
    squat_level: int = Field(default=1, ge=1, le=5)
    hinge_level: int = Field(default=1, ge=1, le=5)
    aerobic_level: int = Field(default=1, ge=1, le=5)
    anaerobic_level: int = Field(default=1, ge=1, le=5)

    # Legacy fields (maintained for backwards compatibility)
    equipment_list: List[str] = Field(default_factory=list)
    goals: Dict[str, Any] = Field(default_factory=dict)
    injuries: List[str] = Field(default_factory=list)

    class Config:
        json_schema_extra = {
            "example": {
                "name": "John Doe",
                "age": 30,
                "weight_kg": 80.0,
                "equipment_list": ["dumbbells", "bench", "pull-up bar"],
                "goals": {
                    "primary": "build muscle",
                    "target_sessions_per_week": 4
                },
                "injuries": ["lower back strain (recovering)"]
            }
        }


class OnboardingResponse(BaseModel):
    """Response after successful onboarding"""
    user_id: int
    message: str
    initial_plan_summary: str  # AI-generated summary of the training block


# ============================================================================
# Workout Generation Schemas
# ============================================================================

class Exercise(BaseModel):
    """Individual exercise in a workout plan (v2.0 - supports diverse tracking types)"""
    name: str
    tracking_type: TrackingType = TrackingType.WEIGHT_REPS
    order_index: int = 0
    sets: int = Field(..., ge=1, le=10)

    # Target fields (which are used depends on tracking_type)
    target_reps: Optional[int] = Field(None, ge=1, le=50)  # For WEIGHT_REPS, REPS_ONLY
    target_weight_kg: Optional[float] = Field(None, ge=0)  # For WEIGHT_REPS
    target_duration_seconds: Optional[int] = Field(None, ge=0)  # For DURATION, DISTANCE_DURATION
    target_distance_meters: Optional[float] = Field(None, ge=0)  # For DISTANCE_DURATION, DISTANCE_ONLY

    # Coaching and time management
    instruction: Optional[str] = None
    est_duration_seconds: int = 60
    default_rest_seconds: int = 90

    # Legacy/AI fields
    notes: Optional[str] = None  # AI notes like "Increase weight from last session"
    previous_performance: Optional[str] = None  # Last session data

    # Backwards compatibility aliases
    @property
    def reps(self) -> Optional[int]:
        """Alias for target_reps (backwards compatibility)"""
        return self.target_reps

    @property
    def weight_kg(self) -> Optional[float]:
        """Alias for target_weight_kg (backwards compatibility)"""
        return self.target_weight_kg

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Dumbbell Bench Press",
                "tracking_type": "weight_reps",
                "sets": 3,
                "target_reps": 10,
                "target_weight_kg": 25.0,
                "est_duration_seconds": 60,
                "default_rest_seconds": 90,
                "notes": "Increase by 2.5kg from last week"
            }
        }


class WorkoutPlan(BaseModel):
    """Complete workout plan for a session"""
    split_name: str  # e.g., "Push Day", "Pull Day"
    exercises: List[Exercise]
    total_estimated_time_minutes: Optional[int] = None
    ai_context: Optional[str] = None  # Overall context/rationale for the workout

    class Config:
        json_schema_extra = {
            "example": {
                "split_name": "Push Day",
                "exercises": [
                    {
                        "name": "Dumbbell Bench Press",
                        "sets": 3,
                        "reps": 10,
                        "weight_kg": 25.0,
                        "notes": "Increase by 2.5kg from last week"
                    }
                ],
                "total_estimated_time_minutes": 45,
                "ai_context": "Focus on progressive overload for upper body pressing"
            }
        }


class GenerateWorkoutRequest(BaseModel):
    """Request to generate a workout for a specific date"""
    user_id: int
    date: date

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": 1,
                "date": "2025-12-30"
            }
        }


class GenerateWorkoutResponse(BaseModel):
    """Response containing the generated workout"""
    session_id: int
    date: date
    workout_plan: WorkoutPlan


# ============================================================================
# Exercise Logging Schemas
# ============================================================================

class LogSetRequest(BaseModel):
    """Request to log a single exercise set"""
    session_id: int
    exercise_name: str
    set_number: int = Field(..., ge=1)
    weight_kg: Optional[float] = Field(None, ge=0)
    reps: Optional[int] = Field(None, ge=0)
    rpe: Optional[int] = Field(None, ge=1, le=10)  # Rate of Perceived Exertion

    class Config:
        json_schema_extra = {
            "example": {
                "session_id": 1,
                "exercise_name": "Dumbbell Bench Press",
                "set_number": 1,
                "weight_kg": 25.0,
                "reps": 10,
                "rpe": 7
            }
        }


class LogSetResponse(BaseModel):
    """Response after logging a set"""
    log_id: int
    message: str
    recommended_rest_seconds: Optional[int] = None  # AI-suggested rest time
    ai_feedback: Optional[str] = None  # e.g., "Great work! RPE is optimal."


# ============================================================================
# Calendar/Session Retrieval Schemas
# ============================================================================

class WorkoutSessionSummary(BaseModel):
    """Summary of a workout session for calendar view"""
    session_id: int
    date: date
    status: str  # "planned", "in_progress", "completed", "skipped"
    split_name: Optional[str] = None
    completion_percentage: Optional[int] = Field(None, ge=0, le=100)


class GetSessionRequest(BaseModel):
    """Request to retrieve a specific session"""
    user_id: int
    date: date


class GetSessionResponse(BaseModel):
    """Response with full session details"""
    session: WorkoutSessionSummary
    workout_plan: Optional[WorkoutPlan] = None
    logged_sets: List[Dict[str, Any]] = Field(default_factory=list)


# ============================================================================
# Health Check Schemas
# ============================================================================

class HealthCheckResponse(BaseModel):
    """Health check response"""
    status: str  # "healthy" or "degraded"
    api_version: str
    llm_provider: str
    llm_model: str  # The specific model being used
    llm_connection: bool  # True if LLM is reachable
    database_connection: bool


# ============================================================================
# Training Block Schemas (v2.0)
# ============================================================================

class TrainingBlockCreate(BaseModel):
    """Request to create a new training block"""
    user_id: int
    name: str = Field(..., min_length=1, max_length=200)
    start_date: date
    end_date: Optional[date] = None
    goal_type: GoalType = GoalType.GENERAL


class TrainingBlockResponse(BaseModel):
    """Response with training block details"""
    id: int
    user_id: int
    name: str
    start_date: date
    end_date: Optional[date] = None
    goal_type: GoalType
    season_phase: SeasonPhase = SeasonPhase.GENERAL
    created_at: datetime


class StartTrainingBlockRequest(BaseModel):
    """Request to start a new training block"""
    user_id: int
    goal_type: GoalType
    season_phase: SeasonPhase


class StartTrainingBlockResponse(BaseModel):
    """Response after starting a new training block"""
    block_id: int
    message: str
    start_date: date
    goal_type: GoalType
    season_phase: SeasonPhase


# ============================================================================
# User Management Schemas
# ============================================================================

class GetUserResponse(BaseModel):
    """Response for getting user details"""
    user_id: int
    name: str
    age: Optional[int] = None
    weight_kg: Optional[float] = None

    # v2.0: Athletic context
    goal_type: GoalType = GoalType.GENERAL
    experience_level: ExperienceLevel = ExperienceLevel.BEGINNER
    season_phase: SeasonPhase = SeasonPhase.GENERAL
    equipment_profile: List[str] = Field(default_factory=list)

    # v2.0: Athlete DNA (1-5 scale)
    upper_push_level: int = Field(default=1, ge=1, le=5)
    upper_pull_level: int = Field(default=1, ge=1, le=5)
    squat_level: int = Field(default=1, ge=1, le=5)
    hinge_level: int = Field(default=1, ge=1, le=5)
    aerobic_level: int = Field(default=1, ge=1, le=5)
    anaerobic_level: int = Field(default=1, ge=1, le=5)

    # Legacy fields
    equipment_list: List[str] = Field(default_factory=list)
    goals: Dict[str, Any] = Field(default_factory=dict)
    injuries: List[str] = Field(default_factory=list)


class DeleteUserResponse(BaseModel):
    """Response after deleting user"""
    message: str
    deleted_user_id: int
    sessions_deleted: int
    logs_deleted: int


# ============================================================================
# AI-specific Schemas (for internal use in services)
# ============================================================================

class UserContext(BaseModel):
    """
    User context for AI prompt generation.
    This is used internally to build prompts, not exposed via API.
    """
    name: str
    age: Optional[int]
    weight_kg: Optional[float]
    equipment_list: List[str]
    goals: Dict[str, Any]
    injuries: List[str]
    recent_workouts: List[Dict[str, Any]] = Field(default_factory=list)


class WorkoutHistoryEntry(BaseModel):
    """Single workout from history for AI context"""
    date: date
    split_name: str
    exercises: List[Dict[str, Any]]
    completion_status: str
