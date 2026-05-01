"""
Global App State

Centralized state management for the IronOS frontend.
Tracks user session, current workout, navigation, and connectivity status.
"""

from typing import Optional, List
from datetime import date
from dataclasses import dataclass, field


@dataclass
class AppState:
    """
    Global application state.

    Persistent state (survives app restart) is stored in StorageManager.
    This class holds session state (in-memory only).
    """

    # User session
    user_id: Optional[int] = None
    user_name: Optional[str] = None

    # Current workout session
    current_session_id: Optional[int] = None
    current_session_date: Optional[date] = None
    active_exercise_index: int = 0  # Which exercise in the workout is active

    # Navigation
    current_view: str = "loading"  # "loading", "onboarding", "calendar", "workout", "summary", "settings"
    navigation_stack: List[str] = field(default_factory=list)

    # Connectivity
    is_online: bool = True  # Assume online until proven otherwise
    backend_healthy: bool = False
    llm_healthy: bool = False

    # Loading & error states
    is_loading: bool = False
    error_message: Optional[str] = None

    def navigate_to(self, view: str):
        """
        Navigate to a new view and update navigation stack.

        Args:
            view: View name to navigate to
        """
        if self.current_view != view:
            self.navigation_stack.append(self.current_view)
            self.current_view = view

    def navigate_back(self):
        """Navigate to previous view in stack"""
        if self.navigation_stack:
            self.current_view = self.navigation_stack.pop()

    def set_user(self, user_id: int, name: str):
        """Set user information"""
        self.user_id = user_id
        self.user_name = name

    def clear_user(self):
        """Clear user information (used during logout/reset)"""
        self.user_id = None
        self.user_name = None
        self.current_session_id = None
        self.current_session_date = None
        self.active_exercise_index = 0

    def set_current_session(self, session_id: int, session_date: date):
        """Set current workout session"""
        self.current_session_id = session_id
        self.current_session_date = session_date
        self.active_exercise_index = 0

    def clear_current_session(self):
        """Clear current workout session"""
        self.current_session_id = None
        self.current_session_date = None
        self.active_exercise_index = 0

    def set_connectivity(self, is_online: bool, backend_healthy: bool = False, llm_healthy: bool = False):
        """Update connectivity status"""
        self.is_online = is_online
        self.backend_healthy = backend_healthy
        self.llm_healthy = llm_healthy

    def set_loading(self, is_loading: bool, message: Optional[str] = None):
        """Set loading state"""
        self.is_loading = is_loading
        if not is_loading:
            self.error_message = message  # Clear error when loading stops unless new error

    def set_error(self, message: Optional[str]):
        """Set error message"""
        self.error_message = message
        self.is_loading = False
