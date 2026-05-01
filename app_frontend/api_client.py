"""
API Client

HTTP client for IronOS backend API with offline handling.
All methods wrap httpx calls with try/except to handle connection errors gracefully.
"""

import httpx
from typing import Optional, Dict, Any
from datetime import date

from app_frontend.config import API_BASE_URL, TIMEOUT_NORMAL, TIMEOUT_LLM
from app_frontend.storage import StorageManager


class APIClient:
    """
    HTTP client for backend API with offline support.

    Methods return (data, error) tuples where:
    - data: Response dict if successful, None if error
    - error: None if successful, error message string if failed
    """

    def __init__(self, storage: StorageManager):
        """
        Initialize API client.

        Args:
            storage: StorageManager instance for offline caching
        """
        self.base_url = API_BASE_URL
        self.storage = storage
        self.client = httpx.AsyncClient(timeout=TIMEOUT_NORMAL)

    async def close(self):
        """Close the HTTP client (cleanup)"""
        await self.client.aclose()

    # ========================================
    # Health Check
    # ========================================

    async def health_check(self) -> tuple[Optional[Dict], Optional[str]]:
        """
        Check backend health and LLM connectivity.

        Returns:
            (health_data, error)
        """
        try:
            response = await self.client.get(f"{self.base_url}/health")
            if response.status_code == 200:
                return response.json(), None
            else:
                return None, f"Health check failed: {response.status_code}"
        except httpx.ConnectError:
            return None, "Backend offline"
        except Exception as e:
            return None, f"Health check error: {str(e)}"

    # ========================================
    # User Management
    # ========================================

    async def check_user_exists(self, user_id: int) -> tuple[Optional[Dict], Optional[str]]:
        """
        Check if user exists and get profile data.

        Returns:
            (user_data, error)
            - 200: User exists, returns profile
            - 404: User not found
            - Connection error: Backend offline
        """
        try:
            response = await self.client.get(f"{self.base_url}/user/{user_id}")
            if response.status_code == 200:
                return response.json(), None
            elif response.status_code == 404:
                return None, "User not found"
            else:
                return None, f"Error checking user: {response.status_code}"
        except httpx.ConnectError:
            return None, "Backend offline"
        except Exception as e:
            return None, f"Error: {str(e)}"

    async def delete_user(self, user_id: int) -> tuple[Optional[Dict], Optional[str]]:
        """
        Delete user and all associated data (cascade).

        Returns:
            (deletion_summary, error)
        """
        try:
            response = await self.client.delete(f"{self.base_url}/user/{user_id}")
            if response.status_code == 200:
                return response.json(), None
            elif response.status_code == 404:
                return None, "User not found"
            else:
                return None, f"Error deleting user: {response.status_code}"
        except httpx.ConnectError:
            return None, "Backend offline"
        except Exception as e:
            return None, f"Error: {str(e)}"

    async def start_new_training_block(
        self,
        user_id: int,
        goal_type: str,
        season_phase: str
    ) -> tuple[Optional[Dict], Optional[str]]:
        """
        Start a new training block for the user.

        Returns:
            (response_data, error)
        """
        try:
            payload = {
                "user_id": user_id,
                "goal_type": goal_type,
                "season_phase": season_phase
            }
            response = await self.client.post(
                f"{self.base_url}/start_new_block",
                json=payload
            )
            if response.status_code == 200:
                return response.json(), None
            return None, f"Error starting new block: {response.status_code} - {response.text}"
        except httpx.ConnectError:
            return None, "Backend offline"
        except Exception as e:
            return None, f"Error: {str(e)}"

    # ========================================
    # Onboarding
    # ========================================

    async def onboard_user(self, user_data: Dict[str, Any]) -> tuple[Optional[Dict], Optional[str]]:
        """
        Create new user profile and generate initial training plan.

        Args:
            user_data: OnboardingRequest dict

        Returns:
            (onboarding_response, error)
        """
        try:
            # Use LLM timeout for onboarding (generates training philosophy)
            response = await httpx.AsyncClient(timeout=TIMEOUT_LLM).post(
                f"{self.base_url}/onboard",
                json=user_data
            )
            if response.status_code == 200:
                result = response.json()
                # Save user_id to storage
                self.storage.save_user_id(result['user_id'])
                return result, None
            else:
                return None, f"Onboarding failed: {response.status_code} - {response.text}"
        except httpx.ConnectError:
            return None, "Backend offline - cannot onboard without connection"
        except Exception as e:
            return None, f"Error: {str(e)}"

    # ========================================
    # Workout Generation
    # ========================================

    async def generate_session(
        self,
        user_id: int,
        workout_date: date
    ) -> tuple[Optional[Dict], Optional[str]]:
        """
        Generate workout session for a specific date.

        Args:
            user_id: User ID
            workout_date: Date for workout

        Returns:
            (workout_session, error)
        """
        try:
            payload = {
                "user_id": user_id,
                "date": workout_date.isoformat()
            }

            # Use LLM timeout for workout generation
            response = await httpx.AsyncClient(timeout=TIMEOUT_LLM).post(
                f"{self.base_url}/generate_session",
                json=payload
            )

            if response.status_code == 200:
                result = response.json()
                # Cache the generated workout
                self.storage.save_workout_cache(workout_date, result)
                return result, None
            else:
                return None, f"Generation failed: {response.status_code} - {response.text}"
        except httpx.ConnectError:
            return None, "Backend offline - cannot generate workout without connection"
        except Exception as e:
            return None, f"Error: {str(e)}"

    # ========================================
    # Session Retrieval
    # ========================================

    async def get_session(
        self,
        user_id: int,
        workout_date: date
    ) -> tuple[Optional[Dict], Optional[str]]:
        """
        Get workout session for a specific date.

        Falls back to cached data if backend is offline.

        Args:
            user_id: User ID
            workout_date: Date to fetch

        Returns:
            (session_data, error)
        """
        try:
            payload = {
                "user_id": user_id,
                "date": workout_date.isoformat()
            }

            response = await self.client.post(
                f"{self.base_url}/get_session",
                json=payload
            )

            if response.status_code == 200:
                result = response.json()
                # Cache successful fetch
                self.storage.save_workout_cache(workout_date, result)
                return result, None
            elif response.status_code == 404:
                # No workout for this date - not an error, just return None
                return None, None
            else:
                # Try cache fallback
                cached = self.storage.get_workout_cache(workout_date)
                if cached:
                    return cached, "Using cached data (backend error)"
                return None, f"Error: {response.status_code}"
        except httpx.ConnectError:
            # Backend offline - try cache
            cached = self.storage.get_workout_cache(workout_date)
            if cached:
                return cached, None  # Successfully using cache
            return None, "Backend offline and no cached data"
        except Exception as e:
            # Try cache fallback
            cached = self.storage.get_workout_cache(workout_date)
            if cached:
                return cached, f"Using cached data (error: {str(e)})"
            return None, f"Error: {str(e)}"

    # ========================================
    # Exercise Logging
    # ========================================

    async def log_set(self, log_data: Dict[str, Any]) -> tuple[Optional[Dict], Optional[str]]:
        """
        Log a single exercise set.

        Queues to pending_logs if backend is offline.

        Args:
            log_data: LogSetRequest dict

        Returns:
            (log_response, error)
        """
        try:
            # Use LLM timeout for set logging (generates AI feedback)
            response = await httpx.AsyncClient(timeout=TIMEOUT_LLM).post(
                f"{self.base_url}/log_set",
                json=log_data
            )

            if response.status_code == 200:
                return response.json(), None
            else:
                # Backend error - queue for later sync
                self.storage.add_pending_log(log_data)
                return None, f"Queued for sync (backend error: {response.status_code})"
        except httpx.ConnectError:
            # Backend offline - queue for sync
            self.storage.add_pending_log(log_data)
            return None, "Queued for sync (offline)"
        except Exception as e:
            # Unknown error - queue for sync
            self.storage.add_pending_log(log_data)
            return None, f"Queued for sync (error: {str(e)})"

    # ========================================
    # Sync Management
    # ========================================

    async def sync_pending_logs(self) -> tuple[int, int]:
        """
        Attempt to sync all pending logs to backend.

        Returns:
            (success_count, fail_count)
        """
        pending = self.storage.get_pending_logs()
        if not pending:
            return 0, 0

        success_count = 0
        fail_count = 0
        failed_logs = []

        for log_data in pending:
            try:
                response = await httpx.AsyncClient(timeout=TIMEOUT_LLM).post(
                    f"{self.base_url}/log_set",
                    json=log_data
                )
                if response.status_code == 200:
                    success_count += 1
                else:
                    fail_count += 1
                    failed_logs.append(log_data)
            except Exception:
                fail_count += 1
                failed_logs.append(log_data)

        # Update pending logs with only the failed ones
        # Clear all first, then add back the failed ones
        self.storage.clear_all_pending_logs()
        for log in failed_logs:
            self.storage.add_pending_log(log)

        return success_count, fail_count
