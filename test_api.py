#!/usr/bin/env python3
"""
Simple test script to verify IronOS backend API

Tests the core endpoints:
1. Health check
2. User onboarding
3. Workout generation
4. Set logging
"""

import asyncio
import httpx
from datetime import date


BASE_URL = "http://localhost:8000"


async def test_health():
    """Test health check endpoint"""
    print("\n1. Testing Health Check...")
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{BASE_URL}/health")
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   API Status: {data['status']}")
            print(f"   LLM Provider: {data['llm_provider']}")
            print(f"   LLM Connected: {data['llm_connection']}")
            return data['llm_connection']
        return False


async def test_onboarding():
    """Test user onboarding"""
    print("\n2. Testing User Onboarding...")

    payload = {
        "name": "Test User",
        "age": 30,
        "weight_kg": 80.0,
        "equipment_list": ["dumbbells", "bench", "pull-up bar"],
        "goals": {
            "primary": "build muscle",
            "target_sessions_per_week": 4
        },
        "injuries": []
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/onboard",
            json=payload,
            timeout=120.0  # Increased for local LLM processing time
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   User ID: {data['user_id']}")
            print(f"   Plan Summary: {data['initial_plan_summary'][:100]}...")
            return data['user_id']
        else:
            print(f"   Error: {response.text}")
        return None


async def test_workout_generation(user_id: int):
    """Test workout generation"""
    print("\n3. Testing Workout Generation...")

    today = date.today()
    payload = {
        "user_id": user_id,
        "date": today.isoformat()
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/generate_session",
            json=payload,
            timeout=120.0  # Increased for local LLM processing time
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   Session ID: {data['session_id']}")
            print(f"   Split: {data['workout_plan']['split_name']}")
            print(f"   Exercises: {len(data['workout_plan']['exercises'])}")
            for ex in data['workout_plan']['exercises']:
                print(f"     - {ex['name']}: {ex['sets']}x{ex['reps']}")
            return data['session_id']
        else:
            print(f"   Error: {response.text}")
        return None


async def test_log_set(session_id: int):
    """Test logging a set"""
    print("\n4. Testing Set Logging...")

    payload = {
        "session_id": session_id,
        "exercise_name": "Dumbbell Bench Press",
        "set_number": 1,
        "weight_kg": 25.0,
        "reps": 10,
        "rpe": 7
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/log_set",
            json=payload,
            timeout=120.0  # Increased for local LLM processing time
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   Log ID: {data['log_id']}")
            print(f"   Recommended Rest: {data.get('recommended_rest_seconds')}s")
            print(f"   AI Feedback: {data.get('ai_feedback')}")
            return True
        else:
            print(f"   Error: {response.text}")
        return False


async def main():
    """Run all tests"""
    print("=" * 60)
    print("🧪 IronOS API Test Suite")
    print("=" * 60)
    print("Make sure:")
    print("1. Backend server is running (python run_backend.py)")
    print("2. MSTY is running with Llama 3.2 3B loaded")
    print("=" * 60)

    # Test health
    llm_connected = await test_health()

    if not llm_connected:
        print("\n⚠️  WARNING: LLM not connected!")
        print("   Some tests may fail if MSTY is not running.")
        print("   Continuing anyway...")

    # Test onboarding
    user_id = await test_onboarding()

    if not user_id:
        print("\n❌ Onboarding failed. Stopping tests.")
        return

    # Test workout generation
    session_id = await test_workout_generation(user_id)

    if not session_id:
        print("\n❌ Workout generation failed. Stopping tests.")
        return

    # Test set logging
    success = await test_log_set(session_id)

    print("\n" + "=" * 60)
    if success:
        print("✅ All tests passed!")
    else:
        print("⚠️  Some tests failed")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
