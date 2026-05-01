"""
IronOS Frontend - Main Entry Point

Flet-based mobile UI for IronOS gym tracking app.
Runs in desktop mode (390x844) for development, deploys to iPhone for production.
"""

import flet as ft
import asyncio

from app_frontend.config import (
    WINDOW_WIDTH,
    WINDOW_HEIGHT,
    WINDOW_RESIZABLE,
    THEME_MODE,
    USE_MATERIAL_3,
    PRIMARY_COLOR,
)
from app_frontend.state import AppState
from app_frontend.storage import StorageManager
from app_frontend.api_client import APIClient
from app_frontend.views.onboarding import onboarding_view
from app_frontend.views.calendar import calendar_view


async def main(page: ft.Page):
    """
    Main app entry point.

    Handles:
    - Window configuration
    - Theme setup
    - State initialization
    - Startup sequence (health check -> user check -> routing)
    """

    # ========================================
    # Window Configuration
    # ========================================
    page.title = "IronOS"
    page.window_width = WINDOW_WIDTH
    page.window_height = WINDOW_HEIGHT
    page.window_resizable = WINDOW_RESIZABLE
    page.padding = 0
    page.spacing = 0

    # ========================================
    # Theme Configuration
    # ========================================
    page.theme_mode = ft.ThemeMode.DARK if THEME_MODE == "dark" else ft.ThemeMode.LIGHT
    page.theme = ft.Theme(
        color_scheme_seed=PRIMARY_COLOR,
        use_material3=USE_MATERIAL_3,
    )

    # ========================================
    # State Initialization
    # ========================================
    state = AppState()
    storage = StorageManager(page)
    api_client = APIClient(storage)

    # ========================================
    # View Rendering
    # ========================================
    def render_view():
        """Render the current view based on state"""
        page.controls.clear()

        if state.current_view == "loading":
            page.add(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.ProgressRing(),
                            ft.Text(
                                "Loading IronOS...",
                                size=20,
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    expand=True,
                )
            )
        elif state.current_view == "onboarding":
            page.add(onboarding_view(page, state, storage, api_client))
        elif state.current_view == "calendar":
            page.add(calendar_view(page, state, storage, api_client))
        else:
            # Unknown view
            page.add(
                ft.Container(
                    content=ft.Text(
                        f"Unknown view: {state.current_view}",
                        size=20,
                    ),
                    expand=True,
                )
            )

        page.update()

    # ========================================
    # Startup Sequence
    # ========================================
    async def startup_sequence():
        """
        Startup logic:
        1. Check health endpoint
        2. Load user_id from storage
        3. If user_id exists -> Check user still exists in backend
        4. If yes -> Calendar View
        5. If no -> Onboarding View
        """
        state.current_view = "loading"
        render_view()

        # Step 1: Health Check
        health_data, health_error = await api_client.health_check()
        if health_data:
            state.set_connectivity(
                is_online=True,
                backend_healthy=health_data.get("status") == "healthy",
                llm_healthy=health_data.get("llm_connection", False),
            )
            print(f"✓ Backend healthy: {health_data.get('llm_model')}")
        else:
            state.set_connectivity(is_online=False)
            print(f"✗ Backend offline: {health_error}")

        # Step 2: Load user_id from storage
        user_id = storage.get_user_id()

        if user_id:
            print(f"Found user_id in storage: {user_id}")

            # Step 3: Check if user still exists in backend
            if state.is_online:
                user_data, user_error = await api_client.check_user_exists(user_id)
                if user_data:
                    # User exists - go to calendar
                    print(f"✓ User exists: {user_data.get('name')}")
                    state.set_user(user_id, user_data.get("name"))
                    # Cache user data for settings view
                    storage.save_user_data(user_data)
                    state.current_view = "calendar"
                else:
                    # User not found in backend - go to onboarding
                    print(f"✗ User not found: {user_error}")
                    storage.clear_user_id()  # Clear stale user_id
                    state.current_view = "onboarding"
            else:
                # Backend offline but we have cached user_id - assume valid and go to calendar
                print("Backend offline, using cached user_id")
                state.set_user(user_id, "User")  # Use generic name
                state.current_view = "calendar"
        else:
            # No user_id in storage - go to onboarding
            print("No user_id found - going to onboarding")
            state.current_view = "onboarding"

        # Render final view
        render_view()

    # ========================================
    # Start App
    # ========================================
    await startup_sequence()


if __name__ == "__main__":
    ft.run(main)
