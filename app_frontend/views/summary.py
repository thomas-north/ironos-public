"""
Summary View

Post-workout completion screen showing workout statistics.
Displays key metrics like total volume, sets completed, and duration.
"""

import flet as ft
from datetime import datetime, timedelta
from typing import Optional


def summary_view(page: ft.Page, state, storage, api_client, session_id: int, session_date, stats: dict):
    """
    Summary view displayed after completing a workout.

    Args:
        page: Flet page object
        state: AppState instance
        storage: StorageManager instance
        api_client: APIClient instance
        session_id: Workout session ID
        session_date: Date of the workout session
        stats: Dict with workout statistics (total_volume, sets_completed, duration_seconds)

    Returns:
        Flet Container with summary UI
    """

    # Extract stats
    total_volume = stats.get("total_volume", 0)
    sets_completed = stats.get("sets_completed", 0)
    duration_seconds = stats.get("duration_seconds", 0)

    # Format duration
    if duration_seconds > 0:
        duration = str(timedelta(seconds=duration_seconds)).split('.')[0]  # Remove microseconds
    else:
        duration = "N/A"

    # ========================================
    # Helper: Navigation
    # ========================================
    def go_to_dashboard(e):
        """Navigate back to calendar"""
        state.navigate_to("calendar")
        from app_frontend.views.calendar import calendar_view
        page.controls.clear()
        page.add(calendar_view(page, state, storage, api_client))
        page.update()

    # ========================================
    # UI Components
    # ========================================

    # Header
    header = ft.Column(
        [
            ft.Icon(ft.Icons.CHECK_CIRCLE, size=64, color=ft.Colors.GREEN_700),
            ft.Text(
                "Workout Complete!",
                size=32,
                weight=ft.FontWeight.BOLD,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Text(
                session_date.strftime("%B %d, %Y"),
                size=16,
                color=ft.Colors.GREY_400,
                text_align=ft.TextAlign.CENTER,
            ),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=10,
    )

    # Stats cards
    def create_stat_card(label: str, value: str, icon: str, color: str):
        """Create a stat card"""
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(icon, size=32, color=color),
                    ft.Text(
                        value,
                        size=28,
                        weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        label,
                        size=14,
                        color=ft.Colors.GREY_400,
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=8,
            ),
            padding=20,
            border=ft.border.all(1, ft.Colors.GREY_700),
            border_radius=8,
            expand=True,
        )

    stats_grid = ft.Column(
        [
            create_stat_card(
                "Total Volume",
                f"{total_volume:,.0f} kg",
                ft.Icons.FITNESS_CENTER,
                ft.Colors.BLUE_700,
            ),
            ft.Container(height=10),
            create_stat_card(
                "Sets Completed",
                str(sets_completed),
                ft.Icons.CHECK_CIRCLE_OUTLINE,
                ft.Colors.GREEN_700,
            ),
            ft.Container(height=10),
            create_stat_card(
                "Duration",
                duration,
                ft.Icons.TIMER,
                ft.Colors.ORANGE_700,
            ),
        ],
        spacing=0,
    )

    # Back to dashboard button
    dashboard_button = ft.ElevatedButton(
        "Back to Dashboard",
        width=300,
        height=50,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.BLUE_700,
        ),
        on_click=go_to_dashboard,
    )

    # ========================================
    # Build Complete View
    # ========================================

    return ft.Container(
        content=ft.Column(
            [
                header,
                ft.Divider(height=30, color=ft.Colors.TRANSPARENT),
                stats_grid,
                ft.Divider(height=30, color=ft.Colors.TRANSPARENT),
                ft.Row(
                    [dashboard_button],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ],
            spacing=10,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=20,
        expand=True,
    )
