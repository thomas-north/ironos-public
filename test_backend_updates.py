"""
Test script for new backend endpoints and features.

Tests:
1. GET /user/{user_id} - Check if user exists
2. DELETE /user/{user_id} - Cascade delete user and all data
3. previous_performance field in workout generation
"""

import asyncio
import httpx
from datetime import date

BASE_URL = "http://localhost:8000"


async def test_get_user_exists():
    """Test GET /user/{user_id} with existing user"""
    print("\n1. Testing GET /user/1 (should exist from previous tests)...")

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/user/1",
            timeout=30.0
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   User ID: {data['user_id']}")
            print(f"   Name: {data['name']}")
            print(f"   Equipment: {data['equipment_list']}")
            return True
        elif response.status_code == 404:
            print("   User not found (404) - will create one")
            return False
        else:
            print(f"   Error: {response.text}")
            return False


async def test_get_user_not_found():
    """Test GET /user/{user_id} with non-existent user"""
    print("\n2. Testing GET /user/999 (should not exist)...")

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/user/999",
            timeout=30.0
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 404:
            print("   ✓ Correctly returned 404 for non-existent user")
            return True
        else:
            print(f"   ✗ Expected 404 but got {response.status_code}")
            return False


async def test_workout_with_previous_performance():
    """Test workout generation includes previous_performance field"""
    print("\n3. Testing workout generation with previous_performance...")

    today = date.today()
    payload = {
        "user_id": 1,
        "date": today.isoformat()
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/generate_session",
            json=payload,
            timeout=120.0
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   Session ID: {data['session_id']}")
            print(f"   Split: {data['workout_plan']['split_name']}")
            print(f"   Exercises: {len(data['workout_plan']['exercises'])}")

            # Check if previous_performance field exists
            for i, ex in enumerate(data['workout_plan']['exercises'], 1):
                prev_perf = ex.get('previous_performance')
                print(f"   Exercise {i}: {ex['name']}")
                if prev_perf:
                    print(f"      Previous Performance: {prev_perf}")
                else:
                    print(f"      Previous Performance: None (first time)")

            # Verify field exists in schema (even if None)
            if 'previous_performance' in data['workout_plan']['exercises'][0]:
                print("   ✓ previous_performance field is present in Exercise schema")
                return data['session_id']
            else:
                print("   ✗ previous_performance field is missing!")
                return None
        else:
            print(f"   Error: {response.text}")
            return None


async def test_delete_user():
    """Test DELETE /user/{user_id} with cascade"""
    print("\n4. Testing DELETE /user/1 (cascade delete)...")

    async with httpx.AsyncClient() as client:
        response = await client.delete(
            f"{BASE_URL}/user/1",
            timeout=30.0
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"   Message: {data['message']}")
            print(f"   Deleted User ID: {data['deleted_user_id']}")
            print(f"   Sessions Deleted: {data['sessions_deleted']}")
            print(f"   Logs Deleted: {data['logs_deleted']}")
            print("   ✓ User and all associated data deleted successfully")
            return True
        else:
            print(f"   Error: {response.text}")
            return False


async def test_get_deleted_user():
    """Test GET /user/{user_id} after deletion"""
    print("\n5. Testing GET /user/1 after deletion (should return 404)...")

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/user/1",
            timeout=30.0
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 404:
            print("   ✓ Correctly returned 404 for deleted user")
            return True
        else:
            print(f"   ✗ Expected 404 but got {response.status_code}")
            return False


async def main():
    """Run all tests"""
    print("=" * 60)
    print("BACKEND UPDATES TEST SUITE")
    print("=" * 60)

    try:
        # Test 1: GET existing user
        user_exists = await test_get_user_exists()

        # Test 2: GET non-existent user (404)
        await test_get_user_not_found()

        # Test 3: Workout generation with previous_performance
        # (Only if user exists, otherwise it will fail)
        if user_exists:
            await test_workout_with_previous_performance()
        else:
            print("\n3. Skipping workout generation test (no user found)")

        # Test 4: DELETE user (cascade)
        if user_exists:
            await test_delete_user()

            # Test 5: GET deleted user (should 404)
            await test_get_deleted_user()
        else:
            print("\n4-5. Skipping delete tests (no user found)")

        print("\n" + "=" * 60)
        print("TEST SUITE COMPLETED")
        print("=" * 60)
        print("\nNOTE: If user didn't exist, you can run test_api.py first")
        print("to create a user and generate workout data, then run this again.")

    except httpx.ConnectError:
        print("\n✗ ERROR: Could not connect to backend at", BASE_URL)
        print("Make sure the backend is running:")
        print("  python -m backend.main")
    except Exception as e:
        print(f"\n✗ ERROR: {str(e)}")


if __name__ == "__main__":
    asyncio.run(main())
