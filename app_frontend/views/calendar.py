"""
Calendar View

Dashboard with horizontal date strip and workout actions.
Shows workout plans, allows generation, and navigates to active workouts.
"""

import flet as ft
from datetime import datetime, timedelta, date as date_type


def calendar_view(page: ft.Page, state, storage, api_client):
    """
    Calendar view with horizontal date strip and action area.

    Args:
        page: Flet page object
        state: AppState instance
        storage: StorageManager instance
        api_client: APIClient instance

    Returns:
        Flet Container with calendar UI
    """

    # ========================================
    # View State
    # ========================================
    selected_date = datetime.today().date()
    workout_data = {}  # Cache of fetched workouts {date_str: workout_dict}

    # Build date range (today - 3 to today + 3)
    today = datetime.today().date()
    date_range = [today + timedelta(days=i) for i in range(-3, 4)]

    # UI Components (to be updated dynamically)
    action_area_content = ft.Column([])
    day_cards = []

    # ========================================
    # Helper: Create Day Card
    # ========================================
    def create_day_card(target_date):
        """
        Create a day card for the calendar strip.

        Args:
            target_date: datetime.date object

        Returns:
            ft.Container with day card UI
        """
        is_today = target_date == today
        is_selected = target_date == selected_date
        is_past = target_date < today
        is_future = target_date > today

        # Determine status icon and opacity
        date_key = target_date.isoformat()
        workout_response = workout_data.get(date_key)

        # Default opacity: past days are greyed out unless selected
        card_opacity = 0.5 if is_past and not is_selected else 1.0

        if workout_response is None:
            # No workout - but show planned split for future days if available
            status_icon = ft.Icon(ft.Icons.CIRCLE_OUTLINED, size=20, color=ft.Colors.GREY_400)
        else:
            # Extract status from nested response
            session_summary = workout_response.get("session", {})
            status = session_summary.get("status", "planned")

            if status == "completed":
                # Completed
                status_icon = ft.Icon(ft.Icons.CHECK_CIRCLE, size=20, color=ft.Colors.GREEN_700)
                card_opacity = 1.0  # Always full opacity for completed
            else:
                # Planned or in_progress - show fitness icon
                status_icon = ft.Icon(ft.Icons.FITNESS_CENTER, size=20, color=ft.Colors.BLUE_700)

        # Border styling
        border_color = ft.Colors.BLUE_700 if is_today else ft.Colors.GREY_700
        border_width = 3 if is_today else 1

        if is_selected and not is_today:
            border_color = ft.Colors.BLUE_400
            border_width = 2

        # Day card content
        card_content = ft.Column(
            [
                ft.Text(
                    target_date.strftime("%a"),  # Mon, Tue, etc.
                    size=14,
                    weight=ft.FontWeight.BOLD,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(
                    str(target_date.day),  # 1, 2, 3, etc.
                    size=18,
                    text_align=ft.TextAlign.CENTER,
                ),
                status_icon,
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=5,
        )

        # Clickable card
        def on_card_click(e):
            nonlocal selected_date
            selected_date = target_date
            refresh_calendar()

        return ft.Container(
            content=card_content,
            width=70,
            height=100,
            border=ft.border.all(border_width, border_color),
            border_radius=8,
            padding=10,
            on_click=on_card_click,
            opacity=card_opacity,
        )

    # ========================================
    # Helper: Update Action Area
    # ========================================
    def update_action_area():
        """Update action area based on selected_date and workout_data"""
        date_key = selected_date.isoformat()
        workout_response = workout_data.get(date_key)

        action_area_content.controls.clear()

        if workout_response is None:
            # Scenario A: No workout - show Generate button
            action_area_content.controls.append(
                ft.Column(
                    [
                        ft.Text(
                            f"No workout planned for {selected_date.strftime('%B %d')}",
                            size=16,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Container(height=10),
                        generate_button,
                        loading_spinner,
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=10,
                )
            )
        else:
            # Extract session summary and workout plan from API response
            session_summary = workout_response.get("session", {})
            workout_plan = workout_response.get("workout_plan", {})
            status = session_summary.get("status", "planned")
            split_name = session_summary.get("split_name", "Workout")
            exercises = workout_plan.get("exercises", [])
            exercise_count = len(exercises)

            if status == "completed":
                # Scenario C: Completed - show summary
                action_area_content.controls.append(
                    ft.Column(
                        [
                            ft.Icon(ft.Icons.CHECK_CIRCLE, size=48, color=ft.Colors.GREEN_700),
                            ft.Text(
                                "Workout Complete",
                                size=24,
                                weight=ft.FontWeight.BOLD,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Text(
                                split_name,
                                size=18,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Text(
                                f"{exercise_count} exercises completed",
                                size=14,
                                color=ft.Colors.GREY_400,
                                text_align=ft.TextAlign.CENTER,
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=10,
                    )
                )
            else:
                # Scenario B: Planned workout - show split name + Start button
                action_area_content.controls.append(
                    ft.Column(
                        [
                            ft.Text(
                                split_name,
                                size=24,
                                weight=ft.FontWeight.BOLD,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Text(
                                f"{exercise_count} exercises",
                                size=14,
                                color=ft.Colors.GREY_400,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Container(height=10),
                            ft.ElevatedButton(
                                "Start Workout",
                                width=300,
                                height=50,
                                style=ft.ButtonStyle(
                                    color=ft.Colors.WHITE,
                                    bgcolor=ft.Colors.GREEN_700,
                                ),
                                on_click=lambda e: start_workout(date_key),
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=10,
                    )
                )

    # ========================================
    # Helper: Refresh Calendar
    # ========================================
    def refresh_calendar():
        """Refresh all day cards and action area"""
        # Rebuild day cards
        day_cards.clear()
        for target_date in date_range:
            day_cards.append(create_day_card(target_date))

        # Update calendar strip
        calendar_strip.controls.clear()
        calendar_strip.controls.extend(day_cards)

        # Update action area
        update_action_area()

        page.update()

    # ========================================
    # Navigation
    # ========================================
    def start_workout(date_key: str):
        """Navigate to workout view"""
        from datetime import datetime
        from app_frontend.views.workout import workout_view

        # Parse date from date_key
        workout_date = datetime.fromisoformat(date_key).date()

        # Get session_id from workout_data (handle both generate_session and get_session response structures)
        workout_response = workout_data.get(date_key)
        if workout_response:
            # Try to get session_id from top level (generate_session response)
            session_id = workout_response.get("session_id")

            # If not found, try nested structure (get_session response)
            if session_id is None:
                session_summary = workout_response.get("session", {})
                session_id = session_summary.get("session_id")

            # Navigate to workout view
            state.navigate_to("workout")
            page.controls.clear()
            page.add(workout_view(page, state, storage, api_client, session_id, workout_date))
            page.update()

    # ========================================
    # Generate Workout Handler
    # ========================================
    async def handle_generate_workout(e):
        """Handle Generate Workout button click"""
        # Show loading state
        generate_button.disabled = True
        loading_spinner.visible = True
        page.update()

        # Call API
        result, error = await api_client.generate_session(
            user_id=state.user_id,
            workout_date=selected_date
        )

        # Hide loading state
        generate_button.disabled = False
        loading_spinner.visible = False

        if error:
            # Show error
            page.snack_bar = ft.SnackBar(
                content=ft.Text(f"Error: {error}"),
                bgcolor=ft.Colors.RED_700,
            )
            page.snack_bar.open = True
            page.update()
        else:
            # Success - update cache and refresh UI
            date_key = selected_date.isoformat()
            workout_data[date_key] = result

            page.snack_bar = ft.SnackBar(
                content=ft.Text(f"Workout generated for {selected_date.strftime('%B %d')}!"),
                bgcolor=ft.Colors.GREEN_700,
            )
            page.snack_bar.open = True
            refresh_calendar()

    # ========================================
    # Fetch All Workouts
    # ========================================
    async def fetch_all_workouts():
        """Fetch workout data for all dates in range"""
        for target_date in date_range:
            result, error = await api_client.get_session(
                user_id=state.user_id,
                workout_date=target_date
            )
            if result:
                date_key = target_date.isoformat()
                workout_data[date_key] = result

        # After fetching, refresh UI
        refresh_calendar()

    # ========================================
    # UI Components
    # ========================================

    # Generate button and loading spinner
    generate_button = ft.ElevatedButton(
        "Generate Workout",
        width=300,
        height=50,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.BLUE_700,
        ),
        on_click=handle_generate_workout,
    )

    loading_spinner = ft.ProgressRing(visible=False)

    # Header
    user_greeting = f"Hello, {state.user_name}!" if state.user_name else "Hello!"

    def navigate_to_settings(e):
        """Navigate to settings view"""
        state.navigate_to("settings")
        from app_frontend.views.settings import settings_view
        page.controls.clear()
        page.add(settings_view(page, state, storage, api_client))
        page.update()

    header = ft.Row(
        [
            ft.Text(
                user_greeting,
                size=28,
                weight=ft.FontWeight.BOLD,
            ),
            ft.IconButton(
                icon=ft.Icons.SETTINGS,
                on_click=navigate_to_settings,
            ),
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
    )

    # Offline banner (visible when offline)
    offline_banner = ft.Container(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.CLOUD_OFF, size=20, color=ft.Colors.ORANGE_700),
                ft.Text(
                    "Offline mode - some features unavailable",
                    size=14,
                    color=ft.Colors.ORANGE_700,
                ),
            ],
            spacing=10,
        ),
        padding=10,
        bgcolor=ft.Colors.ORANGE_100,
        border_radius=8,
        visible=not state.is_online,
    )

    # Calendar strip (horizontal scroll)
    calendar_strip = ft.Row(
        [],
        spacing=10,
        scroll=ft.ScrollMode.ADAPTIVE,
    )

    # Initialize day cards and populate calendar
    refresh_calendar()

    # Action area (updated dynamically) - already called by refresh_calendar()
    # update_action_area()

    action_area = ft.Container(
        content=action_area_content,
        padding=20,
        border=ft.border.all(1, ft.Colors.GREY_700),
        border_radius=8,
        expand=True,
    )

    # ========================================
    # Build Complete View
    # ========================================

    # Fetch workouts on load
    page.run_task(fetch_all_workouts)

    return ft.Container(
        content=ft.Column(
            [
                header,
                offline_banner,
                ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
                ft.Text("Your Schedule", size=20, weight=ft.FontWeight.BOLD),
                calendar_strip,
                ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
                action_area,
            ],
            spacing=10,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=20,
        expand=True,
    )
