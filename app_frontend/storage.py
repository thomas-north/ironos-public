"""
Local Storage Manager

Persistent client-side storage using JSON file.
Manages user_id, workout cache, and pending exercise logs for offline support.
"""

import json
import os
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import date


class StorageManager:
    """
    File-based persistent storage with typed methods.

    Handles persistence of:
    - user_id (int)
    - workout cache (dict keyed by date string)
    - pending logs (list of log objects waiting to sync)
    """

    def __init__(self, page):
        """
        Initialize storage manager.

        Args:
            page: Flet Page object (kept for compatibility)
        """
        self.page = page

        # Storage file path in user's home directory
        self.storage_dir = Path.home() / ".ironos"
        self.storage_file = self.storage_dir / "storage.json"

        # Ensure storage directory exists
        self.storage_dir.mkdir(exist_ok=True)

        # Initialize storage file if it doesn't exist
        if not self.storage_file.exists():
            self._save_data({})

    def _load_data(self) -> Dict[str, Any]:
        """Load all data from storage file"""
        try:
            with open(self.storage_file, 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _save_data(self, data: Dict[str, Any]):
        """Save all data to storage file"""
        with open(self.storage_file, 'w') as f:
            json.dump(data, f, indent=2)

    # ========================================
    # User ID Management
    # ========================================

    def save_user_id(self, user_id: int):
        """Save user ID to persistent storage"""
        data = self._load_data()
        data["user_id"] = user_id
        self._save_data(data)

    def get_user_id(self) -> Optional[int]:
        """Get user ID from storage, returns None if not set"""
        data = self._load_data()
        user_id = data.get("user_id")
        return int(user_id) if user_id is not None else None

    def clear_user_id(self):
        """Clear user ID from storage (used during reset)"""
        data = self._load_data()
        data.pop("user_id", None)
        self._save_data(data)

    def save_user_data(self, user_data: Dict[str, Any]):
        """Save user profile data to storage"""
        data = self._load_data()
        data["user_data"] = user_data
        self._save_data(data)

    def get_cached_user_data(self) -> Optional[Dict[str, Any]]:
        """Get cached user profile data"""
        data = self._load_data()
        return data.get("user_data")

    # ========================================
    # Workout Cache Management
    # ========================================

    def save_workout_cache(self, workout_date: date, workout_data: Dict[str, Any]):
        """
        Save workout session data to cache.

        Args:
            workout_date: Date of the workout
            workout_data: Full session response from API
        """
        data = self._load_data()
        if "workout_cache" not in data:
            data["workout_cache"] = {}

        date_key = workout_date.isoformat()
        data["workout_cache"][date_key] = workout_data
        self._save_data(data)

    def get_workout_cache(self, workout_date: date) -> Optional[Dict[str, Any]]:
        """
        Get cached workout for a specific date.

        Args:
            workout_date: Date to retrieve

        Returns:
            Workout data dict or None if not cached
        """
        data = self._load_data()
        cache = data.get("workout_cache", {})
        date_key = workout_date.isoformat()
        return cache.get(date_key)

    def _get_all_cached_workouts(self) -> Dict[str, Any]:
        """Get entire workout cache as dict"""
        data = self._load_data()
        return data.get("workout_cache", {})

    def clear_workout_cache(self):
        """Clear all cached workouts (used during reset)"""
        data = self._load_data()
        data.pop("workout_cache", None)
        self._save_data(data)

    # ========================================
    # Pending Logs Management
    # ========================================

    def add_pending_log(self, log_data: Dict[str, Any]):
        """
        Add a log to the pending queue (for offline sync).

        Args:
            log_data: LogSetRequest data dict
        """
        data = self._load_data()
        if "pending_logs" not in data:
            data["pending_logs"] = []

        data["pending_logs"].append(log_data)
        self._save_data(data)

    def get_pending_logs(self) -> List[Dict[str, Any]]:
        """
        Get all pending logs waiting to sync.

        Returns:
            List of log data dicts
        """
        data = self._load_data()
        return data.get("pending_logs", [])

    def clear_pending_log(self, log_index: int):
        """
        Remove a specific log from pending queue after successful sync.

        Args:
            log_index: Index of log to remove
        """
        data = self._load_data()
        logs = data.get("pending_logs", [])
        if 0 <= log_index < len(logs):
            logs.pop(log_index)
            data["pending_logs"] = logs
            self._save_data(data)

    def clear_all_pending_logs(self):
        """Clear all pending logs (used during reset or after successful sync)"""
        data = self._load_data()
        data.pop("pending_logs", None)
        self._save_data(data)

    # ========================================
    # Complete Reset
    # ========================================

    def clear_cache(self):
        """
        Clear cached data but keep user_id.

        Removes:
        - user_data
        - workout cache
        - pending logs
        """
        data = self._load_data()
        data.pop("user_data", None)
        data.pop("workout_cache", None)
        data.pop("pending_logs", None)
        self._save_data(data)

    def clear_all(self):
        """
        Clear all stored data (used for profile reset).

        Removes:
        - user_id
        - user_data
        - workout cache
        - pending logs
        """
        self.clear_user_id()
        self.clear_cache()
