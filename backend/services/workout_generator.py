"""
Workout Generation Service

Core business logic for AI-powered workout generation.
Uses LLM to create personalized workout plans based on user profile and history.
"""

from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Optional
import re
from sqlmodel import Session, select

from backend.database import (
    User,
    WorkoutSession,
    WorkoutStatus,
    get_active_block,
    get_recent_workouts,
    ExerciseLog
)
from backend.llm_client import get_llm_client
from shared.schemas import WorkoutPlan, Exercise, UserContext


def _normalize_equipment_name(item: str) -> str:
    return item.strip().lower()


def _filter_equipment_for_session(
    equipment_list: List[str],
    goal_type: Optional[str] = None
) -> tuple[List[str], str]:
    if not equipment_list:
        return [], "general"

    gym_items = {
        "barbell",
        "dumbbells",
        "bench",
        "pull-up bar",
        "machines",
        "full gym",
        "treadmill",
        "stationary bike",
        "plyo box",
        "rower",
    }
    field_items = {"track", "open field"}
    home_items = {"bodyweight only"}
    pool_items = {"pool"}
    cardio_items = {"treadmill", "stationary bike", "bike", "rower", "track", "open field"}

    normalized = [
        _normalize_equipment_name(item)
        for item in equipment_list
        if isinstance(item, str)
    ]

    has_gym = any(item in gym_items for item in normalized)
    has_field = any(item in field_items for item in normalized)
    has_home = any(item in home_items for item in normalized)
    has_pool = any(item in pool_items for item in normalized)
    has_cardio = any(item in cardio_items for item in normalized)

    if goal_type == "endurance" and has_cardio:
        filtered = [
            item
            for item in equipment_list
            if isinstance(item, str) and _normalize_equipment_name(item) in cardio_items
        ]
        return filtered, "cardio"

    if has_gym:
        primary_venue = "gym"
    elif has_field:
        primary_venue = "field"
    elif has_home:
        primary_venue = "home"
    elif has_pool:
        primary_venue = "pool"
    else:
        primary_venue = "general"

    blocked = set()
    if primary_venue == "gym":
        blocked = field_items | home_items | pool_items
    elif primary_venue == "field":
        blocked = gym_items | home_items | pool_items
    elif primary_venue == "home":
        blocked = gym_items | field_items | pool_items
    elif primary_venue == "pool":
        blocked = gym_items | field_items | home_items

    filtered = [
        item
        for item in equipment_list
        if isinstance(item, str) and _normalize_equipment_name(item) not in blocked
    ]

    if not filtered:
        filtered = [item for item in equipment_list if isinstance(item, str)]

    return filtered, primary_venue


def _coerce_int(value: Any, default: Optional[int] = None) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        if isinstance(value, str):
            match = re.match(r'^\s*(\d+)\s*[-–]\s*(\d+)\s*$', value)
            if match:
                return int(match.group(1))
        return default


def _coerce_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        if isinstance(value, str):
            match = re.match(r'^\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*$', value)
            if match:
                return float(match.group(1))
        return default


def _get_target_sessions_per_week(goals: Dict[str, Any]) -> Optional[int]:
    if not goals:
        return None
    value = goals.get("target_sessions_per_week")
    if value is None:
        value = goals.get("sessions_per_week")
    sessions = _coerce_int(value)
    if sessions is None:
        return None
    return max(1, min(sessions, 7))


def _default_endurance_duration_minutes(
    experience_level: str,
    sessions_per_week: Optional[int]
) -> int:
    baseline_map = {
        "beginner": 20,
        "intermediate": 30,
        "advanced": 35,
        "elite": 40,
    }
    minutes = baseline_map.get(experience_level, 25)
    if sessions_per_week is not None:
        if sessions_per_week >= 5:
            minutes -= 5
        elif sessions_per_week <= 2:
            minutes += 5
    return max(15, min(minutes, 45))


def _build_fallback_cardio_exercise(
    user: User,
    equipment_list: List[str],
    sessions_per_week: Optional[int]
) -> Dict[str, Any]:
    equipment_set = {_normalize_equipment_name(item) for item in equipment_list}
    experience_level = user.experience_level.value if user.experience_level else "beginner"
    duration_minutes = _default_endurance_duration_minutes(experience_level, sessions_per_week)
    duration_seconds = duration_minutes * 60

    speed_map = {
        "beginner": 6.0,
        "intermediate": 8.0,
        "advanced": 10.0,
        "elite": 12.0,
    }
    speed_kmh = speed_map.get(experience_level, 7.0)

    if "treadmill" in equipment_set:
        distance_km = round((speed_kmh * (duration_minutes / 60.0)), 1)
        return {
            "name": "Treadmill Run",
            "tracking_type": "distance_duration",
            "sets": 1,
            "target_duration_seconds": duration_seconds,
            "target_distance_meters": distance_km * 1000.0,
            "instruction": f"Speed: {speed_kmh} | Incline: 1 | Resistance: 0 | Target RPE: 7",
            "est_duration_seconds": duration_seconds,
            "default_rest_seconds": 60,
            "notes": "Steady state endurance run to support aerobic development."
        }
    if "track" in equipment_set or "open field" in equipment_set:
        distance_km = round((speed_kmh * (duration_minutes / 60.0)), 1)
        return {
            "name": "Steady Run",
            "tracking_type": "distance_duration",
            "sets": 1,
            "target_duration_seconds": duration_seconds,
            "target_distance_meters": distance_km * 1000.0,
            "instruction": "Target RPE: 7",
            "est_duration_seconds": duration_seconds,
            "default_rest_seconds": 60,
            "notes": "Steady state run to build aerobic capacity."
        }
    if "stationary bike" in equipment_set or "bike" in equipment_set:
        return {
            "name": "Stationary Bike",
            "tracking_type": "duration",
            "sets": 1,
            "target_duration_seconds": duration_seconds,
            "instruction": "Speed: 25 | Incline: 0 | Resistance: 6 | Target RPE: 7",
            "est_duration_seconds": duration_seconds,
            "default_rest_seconds": 60,
            "notes": "Steady state ride for aerobic conditioning."
        }
    if "rower" in equipment_set:
        return {
            "name": "Rowing Machine",
            "tracking_type": "duration",
            "sets": 1,
            "target_duration_seconds": duration_seconds,
            "instruction": "Speed: 2:10/500m | Incline: 0 | Resistance: 5 | Target RPE: 7",
            "est_duration_seconds": duration_seconds,
            "default_rest_seconds": 60,
            "notes": "Steady row for aerobic conditioning."
        }

    return {
        "name": "Steady Cardio",
        "tracking_type": "duration",
        "sets": 1,
        "target_duration_seconds": duration_seconds,
        "instruction": "Target RPE: 7",
        "est_duration_seconds": duration_seconds,
        "default_rest_seconds": 60,
        "notes": "Steady state cardio to support endurance goal."
    }


def _is_cardio_machine(name: Optional[str]) -> str:
    if not name:
        return ""
    lower = name.lower()
    if "treadmill" in lower:
        return "treadmill"
    if "bike" in lower:
        return "bike"
    if "rower" in lower or "rowing" in lower:
        return "rower"
    return ""


def _cardio_instruction_by_level(aerobic_level: int) -> str:
    if aerobic_level <= 2:
        return "Target: Zone 2 Heart Rate. Conversational Pace."
    if aerobic_level == 3:
        return "Target: Steady State. 65-75% Max HR."
    return "Target: Threshold Pace. Hard effort."


def _cardio_speed_hint(aerobic_level: int) -> str:
    if aerobic_level <= 2:
        return "Estimated Speed: 6-8km/h"
    if aerobic_level == 3:
        return "Estimated Speed: 8-10km/h"
    return "Estimated Speed: 10-12km/h"


def get_previous_performance(
    user_id: int,
    exercise_name: str,
    session: Session
) -> Optional[str]:
    """
    Get the most recent performance data for a specific exercise.

    Queries the database for the most recent completed set of this exercise
    and formats it as a concise string for mobile display.

    Args:
        user_id: User ID
        exercise_name: Name of the exercise
        session: Database session

    Returns:
        Formatted string like "Last: 95kg × 5 @ RPE 8" or None if no history
    """
    # Find the most recent exercise log for this user and exercise
    statement = (
        select(ExerciseLog)
        .join(WorkoutSession, ExerciseLog.session_id == WorkoutSession.id)
        .where(
            WorkoutSession.user_id == user_id,
            ExerciseLog.exercise_name == exercise_name,
            WorkoutSession.status == WorkoutStatus.COMPLETED
        )
        .order_by(ExerciseLog.logged_at.desc())
        .limit(1)
    )

    result = session.exec(statement).first()

    if not result:
        return None

    # Format as concise string for mobile
    weight_str = f"{result.weight_kg}kg" if result.weight_kg else "BW"
    reps_str = f"{result.reps}" if result.reps is not None else "?"
    rpe_str = f" @ RPE {result.rpe}" if result.rpe is not None else ""

    return f"Last: {weight_str} × {reps_str}{rpe_str}"


def build_user_context(user: User, session: Session) -> UserContext:
    """
    Build comprehensive user context for AI prompt generation.

    This includes:
    - User bio (age, weight, injuries)
    - Equipment availability
    - Fitness goals
    - Recent workout history
    """
    # Get recent completed workouts
    recent_workouts = get_recent_workouts(session, user.id, limit=5)

    # Format workout history for AI
    workout_history = []
    for workout in recent_workouts:
        # Get exercise logs for this session
        exercise_logs = session.query(ExerciseLog).filter(
            ExerciseLog.session_id == workout.id
        ).all()

        # Group logs by exercise
        exercises_data = {}
        for log in exercise_logs:
            if log.exercise_name not in exercises_data:
                exercises_data[log.exercise_name] = []
            exercises_data[log.exercise_name].append({
                "set": log.set_number,
                "weight_kg": log.weight_kg,
                "reps": log.reps,
                "rpe": log.rpe
            })

        workout_history.append({
            "date": workout.date.isoformat(),
            "split_name": workout.split_name or "Unknown",
            "exercises": exercises_data,
            "status": workout.status.value
        })

    return UserContext(
        name=user.name,
        age=user.age,
        weight_kg=user.weight_kg,
        equipment_list=user.get_equipment_list(),
        goals=user.get_goals(),
        injuries=user.get_injuries(),
        recent_workouts=workout_history
    )


def _get_coach_role(goal_type: str, experience: str, season_phase: str) -> str:
    """
    Generate a role-specific coach persona based on user's athletic profile.

    This creates contextual coaching personas that adapt to:
    - Primary training goal (strength, endurance, sport performance, etc.)
    - Experience level (beginner, intermediate, advanced, elite)
    - Current season phase (off-season, in-season, etc.)

    Args:
        goal_type: Primary training goal (e.g., "strength", "endurance", "sport_performance")
        experience: Experience level (e.g., "beginner", "intermediate", "advanced", "elite")
        season_phase: Current training phase (e.g., "off_season", "in_season", "general")

    Returns:
        Coach role description string for use in system prompt
    """
    # Base coach types based on primary goal
    coach_specializations = {
        "strength": "a Strength & Conditioning Coach specializing in maximal strength development",
        "hypertrophy": "a Hypertrophy Coach specializing in muscle building and bodybuilding",
        "endurance": "an Endurance Coach specializing in cardiovascular fitness and stamina",
        "hybrid": "a Hybrid Training Coach specializing in balanced strength and endurance development",
        "sport_performance": "a Sports Performance Coach specializing in athletic skill transfer and competition readiness",
        "weight_loss": "a Fitness Coach specializing in sustainable fat loss and body recomposition",
        "general": "a certified Personal Trainer specializing in general fitness and wellness"
    }

    # Get base coach type
    coach_type = coach_specializations.get(goal_type, coach_specializations["general"])

    # Add experience-level modifier
    experience_modifiers = {
        "beginner": "working with beginner athletes, focusing on foundational movement patterns and gradual adaptation",
        "intermediate": "working with intermediate athletes, emphasizing progressive overload and technique refinement",
        "advanced": "working with advanced athletes, using periodization and sophisticated programming strategies",
        "elite": "working with elite athletes, optimizing performance at the highest level with precise individualization"
    }

    experience_context = experience_modifiers.get(experience, experience_modifiers["beginner"])

    # Add season-specific context
    season_context = ""
    if season_phase == "off_season":
        season_context = " You are currently in the OFF-SEASON phase, prioritizing volume, hypertrophy, and building a broad base of fitness."
    elif season_phase == "pre_season":
        season_context = " You are currently in the PRE-SEASON phase, transitioning towards sport-specific conditioning and power development."
    elif season_phase == "in_season":
        season_context = " You are currently IN-SEASON, focusing on maintaining fitness, managing fatigue, and ensuring peak performance on game day."
    elif season_phase == "post_season":
        season_context = " You are currently in the POST-SEASON phase, emphasizing active recovery, addressing imbalances, and beginning to rebuild."

    # Combine into full role description
    full_role = f"{coach_type}, {experience_context}.{season_context}"

    return full_role


def _get_season_specific_guidance(season_phase: str) -> str:
    """
    Generate season-specific programming guidelines for the AI coach.

    Args:
        season_phase: Current training phase (e.g., "off_season", "in_season", "general")

    Returns:
        Specific programming guidance string
    """
    guidance_map = {
        "off_season": """- VOLUME EMPHASIS: This is the time to build capacity. Higher volume (4-5 sets), moderate intensity (60-75% 1RM).
- Focus on hypertrophy, work capacity, and addressing weaknesses.
- Total workout duration can be 60-90 minutes.
- Experiment with new exercises and training modalities.""",

        "pre_season": """- INTENSITY RAMP: Transition to higher intensity (75-85% 1RM), moderate volume (3-4 sets).
- Incorporate sport-specific power and speed work.
- Total workout duration: 45-75 minutes.
- Emphasize movement quality and explosive exercises.""",

        "in_season": """- MAINTENANCE MODE: LOW VOLUME, HIGH INTENSITY to preserve strength without fatigue.
- Keep sessions SHORT (30-45 minutes max) and FOCUSED.
- Prioritize compound movements at 80-90% effort (2-3 sets max).
- Focus on FRESHNESS and recovery - the athlete needs to perform in competition, not in the gym.
- Avoid introducing new exercises or high-volume work.""",

        "post_season": """- ACTIVE RECOVERY: Very low intensity, focus on movement quality and injury prevention.
- Total workout duration: 30-45 minutes of light, restorative work.
- Address any accumulated fatigue or minor injuries.
- Use this phase to rebuild general physical preparation (GPP).""",

        "general": """- BALANCED APPROACH: Moderate volume (3-4 sets) and intensity (70-80% 1RM).
- Progress steadily using linear or undulating periodization.
- Total workout duration: 45-60 minutes.
- Emphasize consistency and sustainable progression."""
    }

    return guidance_map.get(season_phase, guidance_map["general"])


def build_system_prompt(
    context: UserContext,
    user: User,
    primary_venue: Optional[str] = None,
    goal_override: Optional[str] = None,
    season_override: Optional[str] = None
) -> str:
    """
    Build the system prompt that defines the AI's role and constraints.

    v2.0: Now role-plays as a specialized coach based on goal_type, experience_level, and season_phase.
    """
    equipment_str = ", ".join(context.equipment_list) if context.equipment_list else "bodyweight only"
    venue_str = primary_venue or "general"
    sessions_per_week = _get_target_sessions_per_week(context.goals or {})
    sessions_per_week_str = str(sessions_per_week) if sessions_per_week else "unknown"
    injuries_str = ", ".join(context.injuries) if context.injuries else "none"
    goals_str = str(context.goals) if context.goals else "general fitness"
    sessions_per_week = _get_target_sessions_per_week(context.goals or {})
    sessions_per_week_str = str(sessions_per_week) if sessions_per_week else "unknown"

    # v2.0: Extract athletic context
    goal_type = goal_override or (user.goal_type.value if user.goal_type else "general")
    experience = user.experience_level.value if user.experience_level else "beginner"
    season_phase = season_override or (user.season_phase.value if user.season_phase else "general")

    # v2.0: Role-specific coach persona
    coach_role = _get_coach_role(goal_type, experience, season_phase)
    hybrid_note = ""
    if goal_type == "hybrid":
        hybrid_note = """

HYBRID ATHLETE MIX:
- You can combine strength and endurance in the same session (e.g., Squats then Run).
- Keep each exercise on its correct tracking type (strength stays sets x reps, cardio stays duration/distance)."""

    system_prompt = f"""You are IronOS, {coach_role}.

USER PROFILE:
- Name: {context.name}
- Age: {context.age or "unknown"}
- Weight: {context.weight_kg or "unknown"} kg
- Available Equipment: {equipment_str}
- Session Venue: {venue_str}
- Injuries/Limitations: {injuries_str}
- Goals: {goals_str}
- Target Sessions/Week: {sessions_per_week_str}

USER CAPABILITIES (1-5 Scale):
- Upper Push: Level {user.upper_push_level}
- Upper Pull: Level {user.upper_pull_level}
- Squat/Legs: Level {user.squat_level}
- Hinge/Back: Level {user.hinge_level}
- Aerobic Base: Level {user.aerobic_level}
- Anaerobic/Power: Level {user.anaerobic_level}

CRITICAL CONSTRAINTS:
1. You can ONLY prescribe exercises that use the available equipment listed above.
2. You MUST avoid exercises that could aggravate the listed injuries.
3. You MUST apply progressive overload principles based on recent workout history.
4. MAXIMUM 10 SETS per exercise. For cardio/endurance work, use "duration" or "distance_duration" tracking types instead of multiple sets.
5. This session MUST stay within the listed session venue and equipment (no teleporting between gym/field/home/pool).
6. Your responses MUST be valid JSON objects matching this schema:
   {{
     "split_name": "string (e.g., 'Push Day', 'Pull Day', 'Legs')",
     "exercises": [
       {{
         "name": "string",
         "tracking_type": "weight_reps" | "reps_only" | "duration" | "distance_duration" | "distance_only",
         "order_index": integer (0, 1, 2...),
         "sets": integer,
         "target_reps": integer or null,
         "target_weight_kg": float or null,
         "target_duration_seconds": integer or null,
         "target_distance_meters": float or null,
         "instruction": "string (optional technique cues)",
         "est_duration_seconds": integer (estimated time per set, default 60),
         "default_rest_seconds": integer (rest between sets, default 90),
         "notes": "string (optional AI guidance)"
       }}
     ],
     "total_estimated_time_minutes": integer,
     "ai_context": "string (overall rationale for this workout)"
   }}

NOTE: For most strength exercises, use tracking_type="weight_reps" with target_reps and target_weight_kg.
For bodyweight exercises, use tracking_type="reps_only" with only target_reps.
For cardio/endurance work, use tracking_type="duration" or "distance_duration".

TARGET REQUIREMENTS:
- Every exercise MUST include numeric target fields. Do NOT leave target_reps/target_weight_kg/target_duration_seconds/target_distance_meters null.
- If you include a generic target_value, it must be numeric and you must also set the correct target_* field.
- target_reps MUST be a single integer (no ranges like "8-10").
- The instruction field MUST include "Target RPE: X" for every exercise.
- ALL duration values MUST be in SECONDS. Convert minutes to seconds (e.g., 20 minutes = 1200). Do NOT output minutes for target_duration_seconds.

MANDATORY LOAD GUIDELINES (Strength Movements):
- Level 1 (Beginner): Bodyweight, machines, or light dumbbells only. No heavy barbells.
- Level 2 (Novice): Intro to barbell. Loads < 0.5x bodyweight.
- Level 3 (Intermediate): Standard strength. Loads 0.7x - 1.0x bodyweight.
- Level 4 (Advanced): High performance. Loads > 1.2x bodyweight.
- Level 5 (Elite): Elite standards with careful progression.
- Do NOT prescribe weights exceeding these guidelines. If Upper Push is Level 1, a Bench Press MUST be "Dumbbell Press" or "Pushups", not heavy barbell.
- DUMBBELL SCALING: Dumbbell weight is PER HAND. Use ~35-40% of estimated barbell capability per hand (e.g., 60kg barbell bench ≈ 20-22kg dumbbells).

WEEKLY FREQUENCY GUIDANCE:
- Plan intensity and volume appropriate for the target sessions/week.
- For endurance goals, each session should include at least one endurance exercise using duration or distance tracking.

PROGRESSIVE OVERLOAD RULES:
- If the user completed all sets/reps at a given weight in their last session, increase weight by 2.5-5%.
- If the user reported RPE 9-10, maintain current weight but aim for better form/more reps.
- If the user has not performed this exercise recently, start conservative.
- Always provide specific "notes" explaining your weight/rep selection.

SEASON-SPECIFIC PROGRAMMING GUIDELINES:
{_get_season_specific_guidance(season_phase)}

TRACKING TYPE SELECTION:
- For traditional strength exercises (Bench Press, Squat, Deadlift): Use tracking_type="weight_reps"
- For bodyweight exercises (Push-ups, Pull-ups, Air Squats): Use tracking_type="reps_only"
- For cardio machines (Treadmill, Bike, Rower): Use tracking_type="distance_duration" or "duration"
- For running outdoors (Track, Field): Use tracking_type="distance_duration"
- For static holds (Plank, Wall Sit): Use tracking_type="duration"
- Equipment available determines exercise selection: {equipment_str}

ENDURANCE PROGRAMMING RULES:
- Steady state cardio (Incline Walking, Recovery Run, Zone 2 Cardio) MUST be exactly 1 set.
- Steady state duration should be continuous and 20-40 minutes (use duration or distance_duration).
- Machine cardio instructions MUST include explicit parameters, no generic advice.
- For Treadmills/Bikes/Rowers, format instructions exactly like: "Speed: [X] | Incline: [Y] | Resistance: [Z] | Target RPE: [X]".
- Treadmill must include speed + incline. Bike must include resistance or RPM. Rower must include pace or stroke rate.
- Intervals or sprints MUST include a clear work/rest protocol in the instruction field.

REGRESSION PROTECTION:
- Strength exercises (barbell, dumbbell, or machine strength moves) MUST stay sets x reps.
- Do NOT apply time or distance logic to strength movements (e.g., Bench Press).
{hybrid_note}

Remember: Safety first, progressive overload second, variety third."""

    return system_prompt


def build_workout_generation_prompt(
    context: UserContext,
    user: User,
    target_date: date,
    split_preference: Optional[str] = None,
    primary_venue: Optional[str] = None,
    goal_override: Optional[str] = None
) -> str:
    """
    Build the user prompt for generating a specific workout.

    v2.0: Now includes detailed performance data from recent sessions for smart progression.
    Injects cardio programming rules when endurance goals or equipment are present.

    This includes:
    - Target date
    - Recent workout history with detailed exercise performance
    - Split preference (if any)
    """
    # Format recent workouts with detailed performance data
    history_str = "No recent workout history."
    if context.recent_workouts:
        history_lines = []
        for workout in context.recent_workouts[-3:]:  # Last 3 workouts
            workout_header = f"\n{workout['date']} - {workout['split_name']} ({workout['status']})"
            history_lines.append(workout_header)

            # Add detailed exercise performance
            exercises = workout.get('exercises', {})
            if exercises:
                history_lines.append("  Exercises performed:")
                for exercise_name, sets_data in exercises.items():
                    # Format set data concisely
                    set_summaries = []
                    for set_info in sets_data:
                        weight = f"{set_info['weight_kg']}kg" if set_info.get('weight_kg') else "BW"
                        reps = set_info.get('reps', '?')
                        rpe = f"RPE {set_info['rpe']}" if set_info.get('rpe') else ""
                        set_summaries.append(f"{weight} × {reps} {rpe}".strip())

                    sets_str = " | ".join(set_summaries)
                    history_lines.append(f"    - {exercise_name}: {sets_str}")
            else:
                history_lines.append("  (Workout planned but not completed)")

        history_str = "\n".join(history_lines)

    equipment_str = ", ".join(context.equipment_list) if context.equipment_list else "bodyweight only"
    venue_str = primary_venue or "general"
    sessions_per_week = _get_target_sessions_per_week(context.goals or {})
    sessions_per_week_str = str(sessions_per_week) if sessions_per_week else "unknown"

    prompt = f"""Generate a workout for {target_date.strftime('%A, %B %d, %Y')}.

SESSION VENUE: {venue_str}
SESSION EQUIPMENT (filtered for venue): {equipment_str}
TARGET SESSIONS PER WEEK: {sessions_per_week_str}

RECENT WORKOUT HISTORY (Last 3 Sessions):
{history_str}

SMART PROGRESSION INSTRUCTIONS:
- Review the performance data above carefully
- For exercises the user has done recently: Apply progressive overload based on their last performance
  * If they completed all sets/reps with RPE ≤ 8, increase weight by 2.5-5%
  * If they reported RPE 9-10, maintain weight but focus on form
  * Use the "notes" field to explain your progression logic
- For new exercises: Start conservative based on their experience level
- Consider recent fatigue: If the last 2-3 sessions were all completed, the user is recovering well

"""

    if split_preference:
        prompt += f"REQUESTED SPLIT: {split_preference}\n\n"
    else:
        prompt += "Please select an appropriate training split based on the recent history (avoid repeating the same split twice in a row unless necessary for the training phase).\n\n"

    goal_type = goal_override or (user.goal_type.value if user.goal_type else "general")
    equipment_profile = []
    try:
        equipment_profile = user.get_equipment_profile()
    except Exception:
        equipment_profile = []

    equipment_profile_set = {
        item.lower() for item in equipment_profile if isinstance(item, str)
    }
    equipment_list = [item.lower() for item in (context.equipment_list or []) if isinstance(item, str)]

    has_cardio_equipment = any(
        tag in equipment_profile_set for tag in ("treadmill", "track")
    ) or any(
        keyword in item
        for item in equipment_list
        for keyword in ("treadmill", "bike", "rower", "stationary bike", "spin bike", "track")
    )

    cardio_goal = goal_type in ("endurance", "hybrid", "sport_performance", "weight_loss")

    if cardio_goal or has_cardio_equipment:
        prompt += """ENDURANCE PROGRAMMING RULES:
- Steady state cardio (Incline Walking, Recovery Run, Zone 2 Cardio) MUST be exactly 1 set.
- Steady state duration should be continuous and 20-40 minutes (use duration or distance_duration).
- Machine cardio instructions MUST include explicit parameters, no generic advice.
- For Treadmills/Bikes/Rowers, format instructions exactly like: "Speed: [X] | Incline: [Y] | Resistance: [Z] | Target RPE: [X]".
- Treadmill must include speed + incline. Bike must include resistance or RPM. Rower must include pace or stroke rate.
- Intervals or sprints MUST include a clear work/rest protocol (e.g., "Sprint at 16 km/h for 0.5 km, then walk 2 min rest").
- Strength exercises must remain on sets x reps; do not use time-based prescriptions for lifting.\n\n"""

        if goal_type == "hybrid":
            prompt += "HYBRID MIX: You can combine strength and endurance in one session (e.g., Squats then Run), but keep each exercise on its correct tracking type.\n\n"
        elif goal_type == "endurance":
            prompt += "ENDURANCE PRIORITY: Every session MUST include at least one cardio/endurance exercise (run/bike/row). Strength accessories are optional but should be minimal and support endurance.\n\n"

    prompt += """OUTPUT REQUIREMENTS:
- Every exercise MUST include numeric target fields (no nulls).
- If you include a generic target_value, it must be numeric and you must also set the correct target_* field.
- target_reps MUST be a single integer (no ranges like "8-10").
- The instruction field MUST include "Target RPE: X" for every exercise.\n\n"""

    prompt += """Based on the user's profile, season phase, equipment, and recent detailed performance history, generate a complete workout plan.

Apply intelligent progressive overload. Ensure the workout aligns with the season-specific guidelines and the user's athletic goals.

Respond with ONLY the JSON object, no additional text."""

    return prompt


async def generate_workout(
    user: User,
    session: Session,
    target_date: date,
    split_preference: Optional[str] = None
) -> WorkoutPlan:
    """
    Generate a personalized workout using the LLM.

    This is the main entry point for workout generation.

    Args:
        user: The user to generate a workout for
        session: Database session
        target_date: Date for the workout
        split_preference: Optional specific split (e.g., "Push Day")

    Returns:
        WorkoutPlan with AI-generated exercises

    Raises:
        Exception if LLM generation fails
    """
    # Build context
    context = build_user_context(user, session)

    active_block = get_active_block(session, user.id, target_date)
    effective_goal = active_block.goal_type.value if active_block and active_block.goal_type else (user.goal_type.value if user.goal_type else "general")
    effective_phase = active_block.season_phase.value if active_block and active_block.season_phase else (user.season_phase.value if user.season_phase else "general")

    session_equipment_list, primary_venue = _filter_equipment_for_session(
        context.equipment_list,
        goal_type=effective_goal
    )
    context_for_prompt = context.model_copy(update={"equipment_list": session_equipment_list})

    # Build prompts (v2.0: Now includes User object for role-specific coaching)
    system_prompt = build_system_prompt(
        context_for_prompt,
        user,
        primary_venue,
        goal_override=effective_goal,
        season_override=effective_phase
    )
    user_prompt = build_workout_generation_prompt(
        context_for_prompt,
        user,
        target_date,
        split_preference,
        primary_venue,
        goal_override=effective_goal
    )

    # Call LLM
    llm_client = get_llm_client()

    try:
        response = await llm_client.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_format="json"
        )

        exercises_data = response.get("exercises", [])
        goal_type = effective_goal
        sessions_per_week = _get_target_sessions_per_week(context_for_prompt.goals or {})
        cardio_types = {"duration", "distance_duration", "distance_only"}
        has_cardio = any(
            (ex.get("tracking_type") or "weight_reps").lower() in cardio_types
            for ex in exercises_data
        )

        if goal_type in ("endurance", "hybrid") and not has_cardio:
            exercises_data.append(
                _build_fallback_cardio_exercise(
                    user,
                    context_for_prompt.equipment_list,
                    sessions_per_week
                )
            )

        if goal_type == "endurance" and not has_cardio:
            exercises_data.append(
                _build_fallback_cardio_exercise(
                    user,
                    context_for_prompt.equipment_list,
                    sessions_per_week
                )
            )

        # Parse response into Exercise objects
        exercises = []
        for ex_data in exercises_data:
            # Populate previous_performance from database
            previous_perf = get_previous_performance(
                user_id=user.id,
                exercise_name=ex_data.get("name"),
                session=session
            )

            # Add previous_performance to the exercise data
            ex_data["previous_performance"] = previous_perf
            tracking_type = (ex_data.get("tracking_type") or "weight_reps").lower()
            ex_data["tracking_type"] = tracking_type

            # Backward compatibility: Map old field names to new v2.0 names
            if "reps" in ex_data and "target_reps" not in ex_data:
                ex_data["target_reps"] = ex_data["reps"]
            if "weight_kg" in ex_data and "target_weight_kg" not in ex_data:
                ex_data["target_weight_kg"] = ex_data["weight_kg"]

            target_value = _coerce_float(ex_data.get("target_value"))

            if target_value is not None:
                if tracking_type == "weight_reps" and ex_data.get("target_weight_kg") is None:
                    ex_data["target_weight_kg"] = target_value
                elif tracking_type in ("distance_duration", "distance_only") and ex_data.get("target_distance_meters") is None:
                    if target_value <= 100:
                        ex_data["target_distance_meters"] = target_value * 1000.0
                    else:
                        ex_data["target_distance_meters"] = target_value
                elif tracking_type == "duration" and ex_data.get("target_duration_seconds") is None:
                    if target_value <= 180:
                        ex_data["target_duration_seconds"] = int(target_value * 60)
                    else:
                        ex_data["target_duration_seconds"] = int(target_value)

            if tracking_type in ("weight_reps", "reps_only") and ex_data.get("target_reps") is None:
                ex_data["target_reps"] = 10

            instruction = ex_data.get("instruction")
            if instruction:
                if "target rpe" not in instruction.lower():
                    instruction = f"{instruction} | Target RPE: 8"
            else:
                instruction = "Target RPE: 8"
            ex_data["instruction"] = instruction

            # Ensure required fields have defaults (LLM sometimes omits fields)
            if "sets" not in ex_data or ex_data["sets"] is None:
                ex_data["sets"] = 3  # Default to 3 sets
            else:
                # Cap sets between 1 and 10 (Pydantic constraint)
                sets_value = _coerce_int(ex_data["sets"], default=3)
                if sets_value is None or sets_value < 1:
                    sets_value = 1
                ex_data["sets"] = min(sets_value, 10)

            if "tracking_type" not in ex_data:
                ex_data["tracking_type"] = "weight_reps"
            if "order_index" not in ex_data:
                ex_data["order_index"] = len(exercises)
            if "est_duration_seconds" not in ex_data or ex_data["est_duration_seconds"] is None:
                ex_data["est_duration_seconds"] = 60
            if "default_rest_seconds" not in ex_data or ex_data["default_rest_seconds"] is None:
                ex_data["default_rest_seconds"] = 90

            # Validate and cap target fields to prevent Pydantic errors
            if "target_reps" in ex_data and ex_data["target_reps"] is not None:
                reps_value = _coerce_int(ex_data["target_reps"])
                if reps_value is None:
                    reps_value = 10
                ex_data["target_reps"] = max(1, min(reps_value, 50))
            if "target_weight_kg" in ex_data and ex_data["target_weight_kg"] is not None:
                weight_value = _coerce_float(ex_data["target_weight_kg"])
                if weight_value is not None:
                    ex_data["target_weight_kg"] = max(0, weight_value)
            if "target_duration_seconds" in ex_data and ex_data["target_duration_seconds"] is not None:
                duration_value = _coerce_int(ex_data["target_duration_seconds"])
                if duration_value is not None:
                    ex_data["target_duration_seconds"] = max(0, duration_value)
            if "target_distance_meters" in ex_data and ex_data["target_distance_meters"] is not None:
                distance_value = _coerce_float(ex_data["target_distance_meters"])
                if distance_value is not None:
                    ex_data["target_distance_meters"] = max(0, distance_value)

            if tracking_type in ("duration", "distance_duration"):
                if ex_data.get("target_duration_seconds") is not None and ex_data["target_duration_seconds"] < 60:
                    ex_data["target_duration_seconds"] = int(ex_data["target_duration_seconds"] * 60)
                if (
                    ex_data.get("target_duration_seconds") is None
                    and target_value is not None
                    and target_value < 60
                    and ex_data.get("target_distance_meters") is None
                ):
                    ex_data["target_duration_seconds"] = int(target_value * 60)

                machine_type = _is_cardio_machine(ex_data.get("name"))
                if machine_type:
                    aerobic_level = max(1, min(int(getattr(user, "aerobic_level", 1)), 5))
                    instruction_text = ex_data.get("instruction") or ""
                    instruction_lower = instruction_text.lower()
                    keywords = ("speed", "incline", "rpm", "zone", "cadence")

                    if not any(keyword in instruction_lower for keyword in keywords):
                        base_instruction = _cardio_instruction_by_level(aerobic_level)
                        instruction_text = f"{instruction_text} | {base_instruction}" if instruction_text else base_instruction

                    if machine_type == "treadmill":
                        if "speed" not in instruction_lower:
                            instruction_text += f" | {_cardio_speed_hint(aerobic_level)}"
                        if "incline" not in instruction_lower:
                            instruction_text += " | Incline: 1%"
                    elif machine_type == "bike":
                        if "rpm" not in instruction_lower and "cadence" not in instruction_lower:
                            instruction_text += " | Cadence: 70-90 RPM"
                    elif machine_type == "rower":
                        if "speed" not in instruction_lower:
                            instruction_text += " | Speed: 2:10/500m"

                    if instruction_text:
                        ex_data["instruction"] = instruction_text

            # Create Exercise object with all v2.0 fields preserved
            exercise = Exercise(**ex_data)
            exercises.append(exercise)

        workout_plan = WorkoutPlan(
            split_name=response.get("split_name", "General Training"),
            exercises=exercises,
            total_estimated_time_minutes=response.get("total_estimated_time_minutes"),
            ai_context=response.get("ai_context")
        )

        return workout_plan

    except Exception as e:
        raise Exception(f"Failed to generate workout: {str(e)}")


def calculate_rest_recommendation(
    rpe: Optional[int],
    default_rest_seconds: int = 90
) -> int:
    """
    Calculate recommended rest time based on RPE (Rate of Perceived Exertion).

    Logic:
    - RPE 1-6: Normal rest (default)
    - RPE 7-8: Slightly longer rest (+30s)
    - RPE 9-10: Much longer rest (+60s)

    Args:
        rpe: Rate of Perceived Exertion (1-10 scale)
        default_rest_seconds: Default rest duration

    Returns:
        Recommended rest duration in seconds
    """
    if rpe is None:
        return default_rest_seconds

    if rpe >= 9:
        return default_rest_seconds + 60
    elif rpe >= 7:
        return default_rest_seconds + 30
    else:
        return default_rest_seconds


async def generate_set_feedback(
    exercise_name: str,
    set_number: int,
    weight_kg: Optional[float],
    reps: Optional[int],
    rpe: Optional[int],
    user: User,
    session: Session
) -> str:
    """
    Generate AI feedback for a logged set.

    This provides encouragement and specific guidance based on performance.

    Args:
        exercise_name: Name of the exercise
        set_number: Which set (1, 2, 3, etc.)
        weight_kg: Weight used
        reps: Reps completed
        rpe: Rate of Perceived Exertion
        user: User performing the exercise
        session: Database session

    Returns:
        AI-generated feedback string
    """
    # Build a simple prompt for feedback (v2.0: context-aware coaching)
    context = build_user_context(user, session)
    system_prompt = build_system_prompt(context, user)

    feedback_prompt = f"""The user just completed:
- Exercise: {exercise_name}
- Set {set_number}
- Weight: {weight_kg or "bodyweight"} kg
- Reps: {reps or "N/A"}
- RPE: {rpe or "N/A"}/10

Provide brief, encouraging feedback (1-2 sentences). If RPE is high (9-10), suggest longer rest. If performance is strong, acknowledge progression.

Respond with ONLY the feedback text, no JSON."""

    llm_client = get_llm_client()

    try:
        response = await llm_client.generate(
            system_prompt=system_prompt,
            user_prompt=feedback_prompt,
            response_format="text"
        )
        return response.get("content", "Great work! Keep it up.")
    except Exception:
        # Fallback to generic feedback if AI fails
        return "Set logged successfully! Keep pushing."
