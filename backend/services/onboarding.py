"""
Onboarding Service

Handles new user setup and initial training plan generation.
Creates the user profile and generates the first week of workouts.
"""

from datetime import date, timedelta
from typing import Dict, Any, List
from sqlmodel import Session

from backend.database import User, create_user, get_or_create_default_block
from backend.llm_client import get_llm_client
from shared.schemas import OnboardingRequest, UserContext


async def create_user_and_generate_plan(
    onboarding_data: OnboardingRequest,
    session: Session
) -> Dict[str, Any]:
    """
    Create a new user and generate their initial training plan.

    This is the main onboarding flow:
    1. Create user profile in database
    2. Use LLM to generate a personalized training philosophy/plan
    3. Return user ID and plan summary

    Args:
        onboarding_data: User profile data from onboarding form
        session: Database session

    Returns:
        Dict with user_id and initial_plan_summary
    """
    # Step 1: Create user in database
    user = create_user(
        session=session,
        name=onboarding_data.name,
        age=onboarding_data.age,
        weight_kg=onboarding_data.weight_kg,
        goal_type=onboarding_data.goal_type,
        experience_level=onboarding_data.experience_level,
        season_phase=onboarding_data.season_phase,
        equipment_profile=onboarding_data.equipment_profile,
        upper_push_level=onboarding_data.upper_push_level,
        upper_pull_level=onboarding_data.upper_pull_level,
        squat_level=onboarding_data.squat_level,
        hinge_level=onboarding_data.hinge_level,
        aerobic_level=onboarding_data.aerobic_level,
        anaerobic_level=onboarding_data.anaerobic_level,
        equipment=onboarding_data.equipment_list,
        goals=onboarding_data.goals,
        injuries=onboarding_data.injuries
    )

    # Step 1.5: v2.0 - Create default training block for new user
    today = date.today()
    get_or_create_default_block(session, user.id, today)

    # Step 2: Generate initial training philosophy using LLM
    plan_summary = await generate_initial_plan(user, session)

    return {
        "user_id": user.id,
        "initial_plan_summary": plan_summary
    }


async def generate_initial_plan(user: User, session: Session) -> str:
    """
    Generate an initial training plan summary for the user.

    This creates a personalized training philosophy based on:
    - User goals
    - Available equipment
    - Any injuries/limitations

    Args:
        user: The newly created user
        session: Database session

    Returns:
        AI-generated training plan summary (text)
    """
    equipment_str = ", ".join(user.get_equipment_list()) if user.get_equipment_list() else "bodyweight only"
    injuries_str = ", ".join(user.get_injuries()) if user.get_injuries() else "none"
    goals = user.get_goals()
    goals_str = str(goals) if goals else "general fitness"

    system_prompt = f"""You are IronOS, an expert personal trainer AI.

You are creating a personalized training philosophy for a new user.

USER PROFILE:
- Name: {user.name}
- Age: {user.age or "unknown"}
- Weight: {user.weight_kg or "unknown"} kg
- Available Equipment: {equipment_str}
- Injuries/Limitations: {injuries_str}
- Goals: {goals_str}

Your task is to create a motivating, personalized training plan summary (3-4 paragraphs) that:
1. Acknowledges their specific goals and situation
2. Explains how you'll structure their training (splits, frequency, progression strategy)
3. Addresses any equipment limitations creatively
4. Provides encouragement and sets realistic expectations

Write in a confident, supportive tone. Address the user directly.
"""

    user_prompt = f"""Create a personalized training plan summary for {user.name}.

Focus on:
- How their available equipment will be used effectively
- The training split you'll use (e.g., Push/Pull/Legs, Upper/Lower, Full Body)
- How you'll apply progressive overload principles
- Any modifications needed for their injuries

Keep it motivating but realistic. This is their introduction to IronOS."""

    llm_client = get_llm_client()

    try:
        response = await llm_client.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_format="text"
        )

        return response.get("content", _get_fallback_plan_summary(user))

    except Exception as e:
        # Fallback to a generic plan if LLM fails
        return _get_fallback_plan_summary(user)


def _get_fallback_plan_summary(user: User) -> str:
    """
    Generate a fallback training plan summary if LLM fails.

    This ensures users always get a response, even if the AI is unavailable.
    """
    equipment = user.get_equipment_list()
    equipment_str = ", ".join(equipment) if equipment else "bodyweight exercises"

    return f"""Welcome to IronOS, {user.name}!

I've analyzed your profile and available equipment ({equipment_str}). Based on your goals, I'll be creating personalized workouts that progressively challenge you while respecting your limitations.

Your training will focus on fundamental movement patterns with intelligent progression. Each workout will build on the last, gradually increasing weight, reps, or intensity to ensure continuous improvement.

I'll monitor your performance and adjust recommendations in real-time. If a weight feels too heavy (high RPE), I'll suggest longer rest periods. If you're crushing your targets, we'll increase the challenge.

Let's build something great together. Your first workout is ready when you are."""
