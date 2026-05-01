"""
Settings View

User profile management and app settings.
Allows viewing profile details and resetting the app.
"""

import flet as ft
from shared.schemas import GoalType, SeasonPhase


def settings_view(page: ft.Page, state, storage, api_client):
    """
    Settings view for profile management and app reset.

    Args:
        page: Flet page object
        state: AppState instance
        storage: StorageManager instance
        api_client: APIClient instance

    Returns:
        Flet Container with settings UI
    """

    # ========================================
    # Helper: Navigation
    # ========================================
    def go_back(e):
        """Return to calendar"""
        state.navigate_to("calendar")
        from app_frontend.views.calendar import calendar_view
        page.controls.clear()
        page.add(calendar_view(page, state, storage, api_client))
        page.update()

    # ========================================
    # Helper: Reset Profile
    # ========================================
    async def handle_reset_profile(e):
        """Handle profile reset with confirmation"""

        # Close the dialog first
        confirm_dialog.open = False
        page.update()

        # Show loading state
        reset_button.disabled = True
        reset_button.text = "Resetting..."
        page.update()

        # Call delete user API
        result, error = await api_client.delete_user(state.user_id)

        if error:
            # Show error
            page.snack_bar = ft.SnackBar(
                content=ft.Text(f"Error: {error}"),
                bgcolor=ft.Colors.RED_700,
            )
            page.snack_bar.open = True
            reset_button.disabled = False
            reset_button.text = "Reset Profile"
            page.update()
        else:
            # Clear storage
            storage.clear_user_id()
            storage.clear_cache()

            # Clear state
            state.clear_user()

            # Show success message
            page.snack_bar = ft.SnackBar(
                content=ft.Text("Profile reset successfully. Returning to onboarding..."),
                bgcolor=ft.Colors.GREEN_700,
            )
            page.snack_bar.open = True
            page.update()

            # Navigate to onboarding after brief delay
            import asyncio
            await asyncio.sleep(1)

            state.navigate_to("onboarding")
            from app_frontend.views.onboarding import onboarding_view
            page.controls.clear()
            page.add(onboarding_view(page, state, storage, api_client))
            page.update()

    def show_reset_confirmation(e):
        """Show confirmation dialog for profile reset"""
        confirm_dialog.open = True
        page.update()

    # ========================================
    # Helper: Start New Training Block
    # ========================================
    async def handle_start_new_block(e):
        """Handle new training block creation"""
        new_block_dialog.open = False
        page.update()

        start_block_button.disabled = True
        start_block_button.text = "Switching..."
        page.update()

        result, error = await api_client.start_new_training_block(
            user_id=state.user_id,
            goal_type=goal_dropdown.value,
            season_phase=season_dropdown.value
        )

        if error:
            page.snack_bar = ft.SnackBar(
                content=ft.Text(f"Error: {error}"),
                bgcolor=ft.Colors.RED_700,
            )
            page.snack_bar.open = True
            start_block_button.disabled = False
            start_block_button.text = "Start New Training Block"
            page.update()
            return

        if state.is_online and state.user_id:
            user_data, user_error = await api_client.check_user_exists(state.user_id)
            if user_data:
                storage.save_user_data(user_data)

        page.snack_bar = ft.SnackBar(
            content=ft.Text("New training block started."),
            bgcolor=ft.Colors.GREEN_700,
        )
        page.snack_bar.open = True
        page.update()

        go_back(e)

    def show_new_block_dialog(e):
        new_block_dialog.open = True
        page.update()

    # ========================================
    # UI Components
    # ========================================

    # Header
    header = ft.Row(
        [
            ft.IconButton(
                icon=ft.Icons.ARROW_BACK,
                on_click=go_back,
            ),
            ft.Text(
                "Settings",
                size=28,
                weight=ft.FontWeight.BOLD,
            ),
        ],
        alignment=ft.MainAxisAlignment.START,
    )

    # Profile section
    profile_data = [
        ("Name", state.user_name or "N/A"),
        ("User ID", str(state.user_id) if state.user_id else "N/A"),
    ]

    current_goal_value = GoalType.GENERAL.value
    current_season_value = SeasonPhase.GENERAL.value

    # Try to fetch additional user data from storage
    try:
        user_cache = storage.get_cached_user_data()
        if user_cache:
            if isinstance(user_cache.get("goal_type"), str):
                current_goal_value = user_cache.get("goal_type")
            if isinstance(user_cache.get("season_phase"), str):
                current_season_value = user_cache.get("season_phase")
            profile_data.extend([
                ("Age", f"{user_cache.get('age', 'N/A')} years"),
                ("Weight", f"{user_cache.get('weight_kg', 'N/A')} kg"),
            ])

            goal_type_value = user_cache.get("goal_type")
            if isinstance(goal_type_value, str):
                profile_data.append(("Current Goal", goal_type_value.replace("_", " ").title()))
            else:
                goals = user_cache.get('goals', {})
                if goals:
                    # Goals is stored as a dict like {"primary_goals": ["Strength", "Hypertrophy"]}
                    if isinstance(goals, dict):
                        primary_goals = goals.get('primary_goals', [])
                        if primary_goals:
                            profile_data.append(("Current Goals", ", ".join(primary_goals)))
                    elif isinstance(goals, list):
                        # Fallback for if goals was stored as a list
                        profile_data.append(("Current Goals", ", ".join(goals)))
    except Exception:
        pass  # Gracefully handle missing cache

    profile_items = []
    for label, value in profile_data:
        profile_items.append(
            ft.Container(
                content=ft.Row(
                    [
                        ft.Text(label, size=16, color=ft.Colors.GREY_400, expand=1),
                        ft.Text(str(value), size=16, weight=ft.FontWeight.BOLD, expand=2),
                    ],
                ),
                padding=10,
            )
        )

    profile_section = ft.Container(
        content=ft.Column(
            [
                ft.Text("Profile", size=20, weight=ft.FontWeight.BOLD),
                ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
                *profile_items,
            ],
            spacing=5,
        ),
        padding=10,
        border=ft.border.all(1, ft.Colors.GREY_700),
        border_radius=8,
    )

    # App info section
    app_info_section = ft.Container(
        content=ft.Column(
            [
                ft.Text("App Info", size=20, weight=ft.FontWeight.BOLD),
                ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Text("Version", size=16, color=ft.Colors.GREY_400, expand=1),
                            ft.Text("v1.0.0", size=16, weight=ft.FontWeight.BOLD, expand=2),
                        ],
                    ),
                    padding=10,
                ),
            ],
            spacing=5,
        ),
        padding=10,
        border=ft.border.all(1, ft.Colors.GREY_700),
        border_radius=8,
    )

    goal_dropdown = ft.Dropdown(
        label="New Goal",
        options=[
            ft.dropdown.Option(GoalType.STRENGTH.value, "Strength"),
            ft.dropdown.Option(GoalType.HYPERTROPHY.value, "Hypertrophy"),
            ft.dropdown.Option(GoalType.ENDURANCE.value, "Endurance"),
            ft.dropdown.Option(GoalType.HYBRID.value, "Hybrid"),
            ft.dropdown.Option(GoalType.SPORT_PERFORMANCE.value, "Sport Performance"),
            ft.dropdown.Option(GoalType.WEIGHT_LOSS.value, "Weight Loss"),
            ft.dropdown.Option(GoalType.GENERAL.value, "General Fitness"),
        ],
        value=current_goal_value,
        text_size=16,
        width=300,
    )

    season_dropdown = ft.Dropdown(
        label="New Season Phase",
        options=[
            ft.dropdown.Option(SeasonPhase.OFF_SEASON.value, "Off-Season"),
            ft.dropdown.Option(SeasonPhase.PRE_SEASON.value, "Pre-Season"),
            ft.dropdown.Option(SeasonPhase.IN_SEASON.value, "In-Season"),
            ft.dropdown.Option(SeasonPhase.POST_SEASON.value, "Post-Season"),
            ft.dropdown.Option(SeasonPhase.GENERAL.value, "General/Year-Round"),
        ],
        value=current_season_value,
        text_size=16,
        width=300,
    )

    start_block_button = ft.ElevatedButton(
        "Start New Training Block",
        width=300,
        height=50,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.BLUE_700,
        ),
        on_click=show_new_block_dialog,
    )

    block_section = ft.Container(
        content=ft.Column(
            [
                ft.Text("Training Block", size=20, weight=ft.FontWeight.BOLD),
                ft.Text(
                    "Switch your training goal and season without losing history.",
                    size=14,
                    color=ft.Colors.GREY_400,
                ),
                ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
                start_block_button,
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=20,
        border=ft.border.all(1, ft.Colors.GREY_700),
        border_radius=8,
    )

    # Danger zone
    reset_button = ft.ElevatedButton(
        "Reset Profile",
        width=300,
        height=50,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.RED_700,
        ),
        on_click=show_reset_confirmation,
    )

    danger_zone = ft.Container(
        content=ft.Column(
            [
                ft.Text("Danger Zone", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.RED_700),
                ft.Text(
                    "Resetting your profile will delete all workout data and return you to onboarding.",
                    size=14,
                    color=ft.Colors.GREY_400,
                ),
                ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
                reset_button,
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=20,
        border=ft.border.all(2, ft.Colors.RED_700),
        border_radius=8,
    )

    # Confirmation dialog
    confirm_dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Confirm Reset"),
        content=ft.Text("Are you sure? This will delete all your workout data and cannot be undone."),
        actions=[
            ft.TextButton("Cancel", on_click=lambda e: setattr(confirm_dialog, 'open', False) or page.update()),
            ft.TextButton(
                "Delete Everything",
                on_click=handle_reset_profile,
                style=ft.ButtonStyle(color=ft.Colors.RED_700),
            ),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )

    new_block_dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Start New Training Block"),
        content=ft.Column(
            [
                goal_dropdown,
                season_dropdown,
            ],
            tight=True,
            spacing=10,
        ),
        actions=[
            ft.TextButton("Cancel", on_click=lambda e: setattr(new_block_dialog, 'open', False) or page.update()),
            ft.ElevatedButton("Confirm & Switch", on_click=handle_start_new_block),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )

    # Add dialog to page overlay
    page.overlay.append(confirm_dialog)
    page.overlay.append(new_block_dialog)

    # ========================================
    # Build Complete View
    # ========================================

    return ft.Container(
        content=ft.Column(
            [
                header,
                ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
                profile_section,
                ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
                app_info_section,
                ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
                block_section,
                ft.Divider(height=30, color=ft.Colors.TRANSPARENT),
                danger_zone,
            ],
            spacing=10,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=20,
        expand=True,
    )
