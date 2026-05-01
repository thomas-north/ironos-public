"""
IronOS Backend API

FastAPI server that provides endpoints for the Flet mobile app.
Handles user onboarding, workout generation, and exercise logging.
"""

from datetime import date, datetime, timezone
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlmodel import Session

from backend.database import (
    init_database,
    get_db_session,
    get_user_by_id,
    get_workout_session,
    log_exercise_set,
    get_or_create_default_block,
    get_active_block,
    WorkoutSession,
    WorkoutStatus,
    ExerciseLog,
    TrainingBlock
)
from backend.llm_client import get_llm_client, load_config
from backend.services.onboarding import create_user_and_generate_plan
from backend.services.user_service import start_new_training_block
from backend.services.workout_generator import (
    generate_workout,
    calculate_rest_recommendation,
    generate_set_feedback
)
from shared.schemas import (
    OnboardingRequest,
    OnboardingResponse,
    GenerateWorkoutRequest,
    GenerateWorkoutResponse,
    LogSetRequest,
    LogSetResponse,
    HealthCheckResponse,
    GetSessionRequest,
    GetSessionResponse,
    GetUserResponse,
    DeleteUserResponse,
    WorkoutSessionSummary,
    WorkoutPlan,
    StartTrainingBlockRequest,
    StartTrainingBlockResponse
)


# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup"""
    # Startup
    config = load_config()
    db_path = config.get('app', {}).get('database_path', 'ironos.db')
    init_database(f"sqlite:///{db_path}")
    print(f"✓ Database initialized: {db_path}")

    yield

    # Shutdown (cleanup if needed)
    print("Shutting down IronOS API...")


# Create FastAPI app
app = FastAPI(
    title="IronOS API",
    description="Local AI Gym Tracker - Backend API",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for local network access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins on local network
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Custom exception handler for validation errors
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Log validation errors for debugging"""
    print(f"⚠️  Validation error on {request.method} {request.url.path}: {exc.errors()}")
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors()},
    )


# Dependency for getting database session
def get_session() -> Session:
    """Dependency to get database session"""
    session = get_db_session()
    try:
        yield session
    finally:
        session.close()


# ============================================================================
# HEALTH CHECK ENDPOINT
# ============================================================================

@app.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """
    Check API health and LLM connection status.

    Returns:
        Health status including LLM connectivity
    """
    config = load_config()
    llm_provider = config['llm']['provider']
    llm_model = config['llm'][llm_provider].get('model', 'unknown')

    # Check LLM connection
    llm_healthy = False
    try:
        llm_client = get_llm_client()
        llm_healthy = await llm_client.health_check()
    except Exception:
        pass

    return HealthCheckResponse(
        status="healthy" if llm_healthy else "degraded",
        api_version="1.0.0",
        llm_provider=llm_provider,
        llm_model=llm_model,
        llm_connection=llm_healthy,
        database_connection=True  # If we got here, DB is working
    )


# ============================================================================
# USER MANAGEMENT ENDPOINTS
# ============================================================================

@app.get("/user/{user_id}", response_model=GetUserResponse)
async def get_user(
    user_id: int,
    session: Session = Depends(get_session)
):
    """
    Get user details by ID.

    Used by frontend on startup to check if user exists and load profile.

    Args:
        user_id: User ID to fetch
        session: Database session (injected)

    Returns:
        User profile data

    Raises:
        404: User not found
    """
    user = get_user_by_id(session, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    return GetUserResponse(
        user_id=user.id,
        name=user.name,
        age=user.age,
        weight_kg=user.weight_kg,
        goal_type=user.goal_type,
        experience_level=user.experience_level,
        season_phase=user.season_phase,
        equipment_profile=user.get_equipment_profile(),
        upper_push_level=user.upper_push_level,
        upper_pull_level=user.upper_pull_level,
        squat_level=user.squat_level,
        hinge_level=user.hinge_level,
        aerobic_level=user.aerobic_level,
        anaerobic_level=user.anaerobic_level,
        equipment_list=user.get_equipment_list(),
        goals=user.get_goals(),
        injuries=user.get_injuries()
    )


@app.delete("/user/{user_id}", response_model=DeleteUserResponse)
async def delete_user(
    user_id: int,
    session: Session = Depends(get_session)
):
    """
    Delete user and all associated data (cascade delete).

    Used by frontend "Reset Profile" feature.

    This endpoint:
    1. Deletes all exercise logs for user's sessions
    2. Deletes all workout sessions for user
    3. Deletes user profile

    Args:
        user_id: User ID to delete
        session: Database session (injected)

    Returns:
        Deletion summary with counts

    Raises:
        404: User not found
    """
    from sqlmodel import select

    # Check user exists
    user = get_user_by_id(session, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    # Get all sessions for this user
    sessions_statement = select(WorkoutSession).where(WorkoutSession.user_id == user_id)
    workout_sessions = list(session.exec(sessions_statement).all())
    session_ids = [ws.id for ws in workout_sessions]

    # Count and delete exercise logs
    logs_deleted = 0
    if session_ids:
        logs_statement = select(ExerciseLog).where(ExerciseLog.session_id.in_(session_ids))
        logs = list(session.exec(logs_statement).all())
        logs_deleted = len(logs)
        for log in logs:
            session.delete(log)

    # Delete workout sessions
    sessions_deleted = len(workout_sessions)
    for ws in workout_sessions:
        session.delete(ws)

    # Delete user
    session.delete(user)
    session.commit()

    return DeleteUserResponse(
        message=f"User {user_id} and all associated data deleted successfully",
        deleted_user_id=user_id,
        sessions_deleted=sessions_deleted,
        logs_deleted=logs_deleted
    )


@app.post("/start_new_block", response_model=StartTrainingBlockResponse)
async def start_new_block(
    request: StartTrainingBlockRequest,
    session: Session = Depends(get_session)
):
    """
    Start a new training block without deleting history.

    Closes the active block, creates a new one, and updates user goal/phase.
    """
    try:
        new_block = start_new_training_block(
            session=session,
            user_id=request.user_id,
            new_goal=request.goal_type,
            new_phase=request.season_phase
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start new block: {str(e)}")

    return StartTrainingBlockResponse(
        block_id=new_block.id,
        message="Training block updated successfully.",
        start_date=new_block.start_date,
        goal_type=new_block.goal_type,
        season_phase=new_block.season_phase
    )


# ============================================================================
# ONBOARDING ENDPOINT
# ============================================================================

@app.post("/onboard", response_model=OnboardingResponse)
async def onboard_user(
    request: OnboardingRequest,
    session: Session = Depends(get_session)
):
    """
    Onboard a new user and generate initial training plan.

    This endpoint:
    1. Creates user profile in database
    2. Generates personalized training philosophy using LLM
    3. Returns user ID and plan summary

    Args:
        request: User profile data
        session: Database session (injected)

    Returns:
        User ID and AI-generated training plan summary
    """
    try:
        result = await create_user_and_generate_plan(request, session)

        return OnboardingResponse(
            user_id=result["user_id"],
            message="Welcome to IronOS! Your profile has been created.",
            initial_plan_summary=result["initial_plan_summary"]
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Onboarding failed: {str(e)}")


# ============================================================================
# WORKOUT GENERATION ENDPOINT
# ============================================================================

@app.post("/generate_session", response_model=GenerateWorkoutResponse)
async def generate_session(
    request: GenerateWorkoutRequest,
    session: Session = Depends(get_session)
):
    """
    Generate a workout session for a specific date.

    This endpoint:
    1. Retrieves user profile and workout history
    2. Uses LLM to generate personalized workout plan
    3. Saves the workout session to database
    4. Returns the workout plan

    Args:
        request: User ID and target date
        session: Database session (injected)

    Returns:
        Generated workout plan with exercises
    """
    # Get user
    user = get_user_by_id(session, request.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Check if session already exists for this date
    existing_session = get_workout_session(session, request.user_id, request.date)
    if existing_session:
        # Return existing workout
        workout_plan = WorkoutPlan(**existing_session.get_workout_plan())
        return GenerateWorkoutResponse(
            session_id=existing_session.id,
            date=existing_session.date,
            workout_plan=workout_plan
        )

    try:
        # v2.0: Get or create active training block
        active_block = get_active_block(session, request.user_id, request.date)
        if not active_block:
            # Auto-create default block if none exists
            active_block = get_or_create_default_block(session, request.user_id, request.date)

        # Generate new workout
        workout_plan = await generate_workout(user, session, request.date)

        # v2.0: Calculate total estimated duration
        total_est_duration = 0
        for exercise in workout_plan.exercises:
            # est_duration_seconds per set * sets + default_rest_seconds * (sets - 1)
            exercise_time = (exercise.est_duration_seconds * exercise.sets)
            rest_time = (exercise.default_rest_seconds * (exercise.sets - 1))
            total_est_duration += exercise_time + rest_time

        # Create workout session in database
        workout_session = WorkoutSession(
            user_id=user.id,
            block_id=active_block.id,
            date=request.date,
            status=WorkoutStatus.PLANNED,
            split_name=workout_plan.split_name,
            total_est_duration=total_est_duration
        )
        workout_session.set_workout_plan(workout_plan.model_dump())

        session.add(workout_session)
        session.commit()
        session.refresh(workout_session)

        return GenerateWorkoutResponse(
            session_id=workout_session.id,
            date=workout_session.date,
            workout_plan=workout_plan
        )

    except Exception as e:
        # Print full traceback to console for debugging
        import traceback
        print("\n" + "="*80)
        print("ERROR IN /generate_session:")
        print("="*80)
        traceback.print_exc()
        print("="*80 + "\n")
        raise HTTPException(status_code=500, detail=f"Workout generation failed: {str(e)}")


# ============================================================================
# EXERCISE LOGGING ENDPOINT
# ============================================================================

@app.post("/log_set", response_model=LogSetResponse)
async def log_set(
    request: LogSetRequest,
    session: Session = Depends(get_session)
):
    """
    Log a single exercise set.

    This endpoint:
    1. Saves the set data to database
    2. Calculates recommended rest time based on RPE
    3. Generates AI feedback for the set
    4. Updates session status to "in_progress"

    Args:
        request: Set logging data
        session: Database session (injected)

    Returns:
        Log confirmation with rest recommendation and AI feedback
    """
    # Verify session exists
    workout_session = session.get(WorkoutSession, request.session_id)
    if not workout_session:
        raise HTTPException(status_code=404, detail="Workout session not found")

    # Get user for AI feedback
    user = get_user_by_id(session, workout_session.user_id)

    try:
        # Calculate recommended rest
        config = load_config()
        default_rest = config.get('app', {}).get('default_rest_timer', 90)
        recommended_rest = calculate_rest_recommendation(request.rpe, default_rest)

        # Log the set
        exercise_log = log_exercise_set(
            session=session,
            session_id=request.session_id,
            exercise_name=request.exercise_name,
            set_number=request.set_number,
            weight_kg=request.weight_kg,
            reps=request.reps,
            rpe=request.rpe
        )

        # Update exercise log with rest recommendation
        exercise_log.recommended_rest_seconds = recommended_rest
        session.add(exercise_log)

        # Update session status to in_progress if it was planned
        if workout_session.status == WorkoutStatus.PLANNED:
            workout_session.status = WorkoutStatus.IN_PROGRESS
            workout_session.started_at = datetime.now(timezone.utc)
            session.add(workout_session)

        session.commit()

        # Generate AI feedback asynchronously (optional, can fail gracefully)
        ai_feedback = None
        try:
            ai_feedback = await generate_set_feedback(
                exercise_name=request.exercise_name,
                set_number=request.set_number,
                weight_kg=request.weight_kg,
                reps=request.reps,
                rpe=request.rpe,
                user=user,
                session=session
            )

            # Save AI feedback to exercise log
            if ai_feedback:
                exercise_log.ai_notes = ai_feedback
                session.add(exercise_log)
                session.commit()

        except Exception:
            # AI feedback is optional, don't fail the request
            ai_feedback = "Set logged successfully!"

        return LogSetResponse(
            log_id=exercise_log.id,
            message="Set logged successfully!",
            recommended_rest_seconds=recommended_rest,
            ai_feedback=ai_feedback
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to log set: {str(e)}")


# ============================================================================
# SESSION RETRIEVAL ENDPOINT
# ============================================================================

@app.post("/get_session", response_model=GetSessionResponse)
async def get_session_endpoint(
    request: GetSessionRequest,
    session: Session = Depends(get_session)
):
    """
    Retrieve a workout session for a specific date.

    Args:
        request: User ID and date
        session: Database session (injected)

    Returns:
        Session details including workout plan and logged sets
    """
    workout_session = get_workout_session(session, request.user_id, request.date)

    if not workout_session:
        raise HTTPException(status_code=404, detail="No workout found for this date")

    # Get logged sets
    from sqlmodel import select
    statement = select(ExerciseLog).where(ExerciseLog.session_id == workout_session.id)
    logged_sets = session.exec(statement).all()

    # Format logged sets
    logged_sets_data = [
        {
            "exercise_name": log.exercise_name,
            "set_number": log.set_number,
            "weight_kg": log.weight_kg,
            "reps": log.reps,
            "rpe": log.rpe,
            "ai_notes": log.ai_notes
        }
        for log in logged_sets
    ]

    # Calculate completion percentage
    total_sets_planned = 0
    if workout_session.workout_plan:
        plan = workout_session.get_workout_plan()
        for exercise in plan.get("exercises", []):
            total_sets_planned += exercise.get("sets", 0)

    completion_pct = 0
    if total_sets_planned > 0:
        completion_pct = min(100, int((len(logged_sets) / total_sets_planned) * 100))

    session_summary = WorkoutSessionSummary(
        session_id=workout_session.id,
        date=workout_session.date,
        status=workout_session.status.value,
        split_name=workout_session.split_name,
        completion_percentage=completion_pct
    )

    workout_plan = None
    if workout_session.workout_plan:
        workout_plan = WorkoutPlan(**workout_session.get_workout_plan())

    return GetSessionResponse(
        session=session_summary,
        workout_plan=workout_plan,
        logged_sets=logged_sets_data
    )


# ============================================================================
# COMPLETE SESSION ENDPOINT
# ============================================================================

@app.post("/complete_session")
async def complete_session(
    request: dict,
    session: Session = Depends(get_session)
):
    """
    Mark a workout session as completed.

    Args:
        request: Dict with session_id
        session: Database session (injected)

    Returns:
        Success message
    """
    session_id = request.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")

    workout_session = session.get(WorkoutSession, session_id)
    if not workout_session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Mark as completed
    workout_session.status = WorkoutStatus.COMPLETED
    workout_session.completed_at = datetime.now(timezone.utc)
    session.add(workout_session)
    session.commit()

    return {"message": "Workout completed successfully"}


# ============================================================================
# ROOT ENDPOINT
# ============================================================================

@app.get("/")
async def root():
    """Root endpoint with API info"""
    return {
        "name": "IronOS API",
        "version": "1.0.0",
        "description": "Local AI Gym Tracker Backend",
        "status": "online"
    }


if __name__ == "__main__":
    import uvicorn

    config = load_config()
    host = config.get('app', {}).get('backend_host', '0.0.0.0')
    port = config.get('app', {}).get('backend_port', 8000)

    print(f"🚀 Starting IronOS API on {host}:{port}")
    uvicorn.run(app, host=host, port=port)
