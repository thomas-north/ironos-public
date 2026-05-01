"""
Workout View

Active workout session with exercise logging.
Displays workout plan, collects set data, shows rest timer and AI feedback.
"""

import flet as ft
from datetime import datetime
import asyncio
import re


def workout_view(page: ft.Page, state, storage, api_client, session_id: int, workout_date):
    """
    Active workout view with exercise logging.

    Args:
        page: Flet page object
        state: AppState instance
        storage: StorageManager instance
        api_client: APIClient instance
        session_id: ID of the workout session
        workout_date: date object for the workout

    Returns:
        Flet Container with workout UI
    """

    # View state
    workout_data = {}
    exercise_cards = []
    rest_timer_text = ft.Text("Complete a set to start timer", size=14, color=ft.Colors.GREY_400)
    rest_timer_running = False
    current_timer_task = None
    recommended_rest_seconds = 90  # Default

    # ========================================
    # Helper: Show Rest Timer
    # ========================================
    async def start_rest_timer(seconds: int, ai_recommended: bool = True):
        """Start countdown rest timer with adjustable duration"""
        nonlocal rest_timer_running, current_timer_task, recommended_rest_seconds

        rest_timer_running = True
        if ai_recommended:
            recommended_rest_seconds = seconds

        for remaining in range(seconds, 0, -1):
            if not rest_timer_running:
                # Timer was cancelled
                break

            rest_timer_text.value = f"Rest: {remaining}s"
            rest_timer_text.size = 32
            rest_timer_text.color = ft.Colors.ORANGE_700
            rest_timer_text.weight = ft.FontWeight.BOLD

            # Show quick-select buttons
            rest_timer_buttons.visible = True

            # Safe page update - handle destroyed session
            try:
                page.update()
            except RuntimeError:
                # Page session destroyed (user navigated away)
                rest_timer_running = False
                break

            await asyncio.sleep(1)

        if rest_timer_running:
            # Timer complete
            rest_timer_text.value = "Ready for next set!"
            rest_timer_text.color = ft.Colors.GREEN_700
            rest_timer_buttons.visible = False

            try:
                page.update()
            except RuntimeError:
                rest_timer_running = False
                return

            # Reset after 2 seconds
            await asyncio.sleep(2)
            rest_timer_text.value = "Complete a set to start timer"
            rest_timer_text.size = 14
            rest_timer_text.color = ft.Colors.GREY_400
            rest_timer_text.weight = ft.FontWeight.NORMAL

            try:
                page.update()
            except RuntimeError:
                pass  # Session destroyed, ignore

        rest_timer_running = False

    def adjust_rest_timer(new_seconds: int):
        """Restart timer with new duration"""
        nonlocal rest_timer_running

        # Cancel current timer
        rest_timer_running = False

        # Start new timer
        async def run_new_timer():
            await asyncio.sleep(0.1)  # Brief pause to let old timer finish
            await start_rest_timer(new_seconds, ai_recommended=False)

        page.run_task(run_new_timer)

    # ========================================
    # Helper: Formatting
    # ========================================
    def _format_number(value: float | int | None) -> str | None:
        if value is None:
            return None
        if isinstance(value, int):
            return str(value)
        return f"{value:.2f}".rstrip("0").rstrip(".")

    def _format_distance_km(distance_km: float | None) -> str | None:
        return _format_number(distance_km)

    def _format_duration(total_seconds: int | None) -> str | None:
        if total_seconds is None:
            return None
        total_seconds = max(0, int(total_seconds))
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:02d}"

    def _format_previous_performance(previous_perf: str | None, tracking_type: str) -> str | None:
        if not previous_perf:
            return None

        tracking_type = (tracking_type or "weight_reps").lower()
        if tracking_type == "weight_reps":
            return previous_perf

        weight_value = None
        reps_value = None
        rpe_value = None

        weight_match = re.search(r"Last:\s*([0-9]*\.?[0-9]+)kg", previous_perf)
        if weight_match:
            weight_value = float(weight_match.group(1))

        reps_match = re.search(r"[×x]\s*([0-9]+)", previous_perf)
        if reps_match:
            reps_value = int(reps_match.group(1))

        rpe_match = re.search(r"RPE\s*([0-9]+)", previous_perf)
        if rpe_match:
            rpe_value = int(rpe_match.group(1))

        if tracking_type == "reps_only" and reps_value is not None:
            text = f"Last: {reps_value} reps"
            if rpe_value is not None:
                text += f" @ RPE {rpe_value}"
            return text

        if tracking_type == "duration" and reps_value is not None:
            duration_str = _format_duration(reps_value)
            if duration_str:
                text = f"Last: {duration_str}"
                if rpe_value is not None:
                    text += f" @ RPE {rpe_value}"
                return text

        if tracking_type == "distance_only" and weight_value is not None:
            distance_str = _format_distance_km(weight_value)
            if distance_str:
                return f"Last: {distance_str}km"

        if tracking_type == "distance_duration" and weight_value is not None and reps_value is not None:
            distance_str = _format_distance_km(weight_value)
            duration_str = _format_duration(reps_value)
            if distance_str and duration_str:
                return f"Last: {distance_str}km in {duration_str}"

        return previous_perf

    # ========================================
    # Helper: Log Set
    # ========================================
    async def log_set(
        exercise_name: str,
        set_number: int,
        weight_kg: float | None,
        reps: int | None,
        rpe: int | None,
        card_index: int,
        tracking_type: str
    ):
        """Log a set to the backend with optimistic UI updates"""

        # OPTIMISTIC UPDATE: Immediately mark set as complete and start timer
        if card_index < len(exercise_cards):
            # Store the logged values for next set auto-fill
            tracking_type = (tracking_type or "weight_reps").lower()
            if tracking_type == "weight_reps":
                if weight_kg is not None:
                    exercise_cards[card_index]["last_weight"] = weight_kg
                if reps is not None:
                    exercise_cards[card_index]["last_reps"] = reps
                if rpe is not None:
                    exercise_cards[card_index]["last_rpe"] = rpe
            elif tracking_type == "reps_only":
                if reps is not None:
                    exercise_cards[card_index]["last_reps"] = reps
                if rpe is not None:
                    exercise_cards[card_index]["last_rpe"] = rpe
            elif tracking_type == "duration":
                if reps is not None:
                    exercise_cards[card_index]["last_duration_seconds"] = reps
            elif tracking_type == "distance_duration":
                if weight_kg is not None:
                    exercise_cards[card_index]["last_distance_km"] = weight_kg
                if reps is not None:
                    exercise_cards[card_index]["last_duration_seconds"] = reps
            elif tracking_type == "distance_only":
                if weight_kg is not None:
                    exercise_cards[card_index]["last_distance_km"] = weight_kg

            # Increment current set
            exercise_cards[card_index]["current_set"] += 1

            # Update UI immediately
            exercise_cards[card_index]["container"].content = create_exercise_card_content(card_index)
            page.update()

        # Start rest timer immediately (use default 90s, will adjust if API returns different)
        rest_timer_text.value = "Rest: 90s"
        rest_timer_text.size = 32
        rest_timer_text.color = ft.Colors.ORANGE_700
        rest_timer_text.weight = ft.FontWeight.BOLD
        page.update()

        # Background API call with explicit type conversion
        log_data = {
            "session_id": int(session_id),
            "exercise_name": str(exercise_name),
            "set_number": int(set_number),
            "weight_kg": float(weight_kg) if weight_kg is not None else None,
            "reps": int(reps) if reps is not None else None,
            "rpe": int(rpe) if rpe is not None else None,
        }

        result, error = await api_client.log_set(log_data)

        if error:
            # Rollback optimistic update
            if card_index < len(exercise_cards):
                exercise_cards[card_index]["current_set"] -= 1
                exercise_cards[card_index]["container"].content = create_exercise_card_content(card_index)
                page.update()

            # Show error
            page.snack_bar = ft.SnackBar(
                content=ft.Text(f"Error: {error}"),
                bgcolor=ft.Colors.RED_700,
            )
            page.snack_bar.open = True
            page.update()
        else:
            # Show AI feedback quietly (non-blocking)
            ai_feedback = result.get("ai_feedback", "Set logged!")
            page.snack_bar = ft.SnackBar(
                content=ft.Text(ai_feedback),
                bgcolor=ft.Colors.GREEN_700,
                duration=2000,
            )
            page.snack_bar.open = True
            page.update()

            # Adjust rest timer if API recommendation differs from default
            recommended_rest = result.get("recommended_rest_seconds", 90)

            # Update rest timer buttons to highlight the recommended duration
            rest_timer_buttons.controls.clear()
            rest_timer_buttons.controls.extend([
                create_rest_button(60, is_recommended=(recommended_rest == 60)),
                create_rest_button(90, is_recommended=(recommended_rest == 90)),
                create_rest_button(120, is_recommended=(recommended_rest == 120)),
            ])

            # Start timer with AI recommendation
            async def run_timer():
                await start_rest_timer(recommended_rest)

            page.run_task(run_timer)

    # ========================================
    # Helper: Input Row
    # ========================================
    def _build_input_row(
        exercise: dict,
        exercise_data: dict,
        tracking_type: str,
        current_set: int,
        card_index: int
    ) -> ft.Control:
        tracking_type = (tracking_type or "weight_reps").lower()

        def _prefer_last_value(last_key: str, target_value):
            last_value = exercise_data.get(last_key)
            if last_value is not None:
                return last_value
            return target_value

        def _parse_required_float(value: str | None, label: str) -> float:
            if not value or not value.strip():
                raise ValueError(f"{label} is required")
            try:
                number = float(value.strip())
            except ValueError:
                raise ValueError(f"{label} must be a number")
            if number < 0:
                raise ValueError(f"{label} must be positive")
            return number

        def _parse_required_int(value: str | None, label: str) -> int:
            if not value or not value.strip():
                raise ValueError(f"{label} is required")
            try:
                number = int(value.strip())
            except ValueError:
                raise ValueError(f"{label} must be a number")
            if number < 0:
                raise ValueError(f"{label} must be positive")
            return number

        def _parse_optional_int(value: str | None, label: str) -> int:
            if not value or not value.strip():
                return 0
            try:
                number = int(value.strip())
            except ValueError:
                raise ValueError(f"{label} must be a number")
            if number < 0:
                raise ValueError(f"{label} must be positive")
            return number

        def _safe_int_value(value):
            try:
                return int(value)
            except (TypeError, ValueError):
                return None

        def _safe_float_value(value):
            try:
                return float(value)
            except (TypeError, ValueError):
                return None

        target_reps = exercise.get("target_reps", exercise.get("reps"))
        target_weight = exercise.get("target_weight_kg", exercise.get("weight_kg"))
        target_duration = exercise.get("target_duration_seconds")
        target_distance_meters = exercise.get("target_distance_meters")
        target_value = exercise.get("target_value")
        target_value = _safe_float_value(target_value)

        if tracking_type == "weight_reps" and target_weight is None and target_value is not None:
            target_weight = target_value
        if tracking_type == "duration" and target_duration is None and target_value is not None:
            target_duration = int(target_value * 60)

        target_distance_km = None
        if target_distance_meters is not None:
            distance_meters = _safe_float_value(target_distance_meters)
            if distance_meters is not None:
                target_distance_km = distance_meters / 1000.0
        elif tracking_type in ("distance_duration", "distance_only") and target_value is not None:
            target_distance_km = target_value

        target_reps = _safe_int_value(target_reps)
        target_weight = _safe_float_value(target_weight)
        target_duration = _safe_int_value(target_duration)

        default_reps = _prefer_last_value("last_reps", target_reps)
        default_weight = _prefer_last_value("last_weight", target_weight)
        default_distance = _prefer_last_value("last_distance_km", target_distance_km)
        default_duration = _prefer_last_value("last_duration_seconds", target_duration)
        default_rpe = exercise_data.get("last_rpe")

        weight_value = _format_number(default_weight) or ""
        reps_value = _format_number(default_reps) or ""
        distance_value = _format_number(default_distance) or ""

        minutes_value = ""
        seconds_value = ""
        if default_duration is not None:
            total_seconds = max(0, int(default_duration))
            minutes_value = str(total_seconds // 60)
            seconds_value = f"{total_seconds % 60:02d}"

        weight_field = ft.TextField(
            label="Weight (kg)",
            value=weight_value,
            keyboard_type=ft.KeyboardType.NUMBER,
            width=110,
            height=50,
            text_size=14,
        )

        reps_field = ft.TextField(
            label="Reps",
            value=reps_value,
            keyboard_type=ft.KeyboardType.NUMBER,
            width=80,
            height=50,
            text_size=14,
        )

        distance_field = ft.TextField(
            label="Distance (km)",
            value=distance_value,
            keyboard_type=ft.KeyboardType.NUMBER,
            width=120,
            height=50,
            text_size=14,
        )

        minutes_field = ft.TextField(
            label="Min",
            value=minutes_value,
            keyboard_type=ft.KeyboardType.NUMBER,
            width=70,
            height=50,
            text_size=14,
        )

        seconds_field = ft.TextField(
            label="Sec",
            value=seconds_value,
            keyboard_type=ft.KeyboardType.NUMBER,
            width=70,
            height=50,
            text_size=14,
        )

        rpe_dropdown = ft.Dropdown(
            label="RPE",
            value=str(default_rpe) if default_rpe is not None else None,
            options=[ft.dropdown.Option(str(i)) for i in range(1, 11)],
            width=80,
            height=50,
            text_size=14,
        )

        async def handle_log(e):
            """Handle log button click"""
            try:
                if tracking_type == "weight_reps":
                    weight = _parse_required_float(weight_field.value, "Weight")
                    reps = _parse_required_int(reps_field.value, "Reps")
                    rpe = _parse_required_int(rpe_dropdown.value, "RPE")

                    if rpe < 1 or rpe > 10:
                        raise ValueError("RPE must be between 1-10")

                    await log_set(
                        exercise.get("name"),
                        current_set,
                        weight,
                        reps,
                        rpe,
                        card_index,
                        tracking_type
                    )
                elif tracking_type == "reps_only":
                    reps = _parse_required_int(reps_field.value, "Reps")
                    rpe = _parse_required_int(rpe_dropdown.value, "RPE")

                    if rpe < 1 or rpe > 10:
                        raise ValueError("RPE must be between 1-10")

                    await log_set(
                        exercise.get("name"),
                        current_set,
                        None,
                        reps,
                        rpe,
                        card_index,
                        tracking_type
                    )
                elif tracking_type == "duration":
                    minutes = _parse_optional_int(minutes_field.value, "Minutes")
                    seconds = _parse_optional_int(seconds_field.value, "Seconds")

                    if minutes == 0 and seconds == 0:
                        raise ValueError("Duration is required")
                    if seconds >= 60:
                        raise ValueError("Seconds must be between 0-59")

                    total_seconds = (minutes * 60) + seconds

                    await log_set(
                        exercise.get("name"),
                        current_set,
                        None,
                        total_seconds,
                        None,
                        card_index,
                        tracking_type
                    )
                elif tracking_type == "distance_duration":
                    distance_km = _parse_required_float(distance_field.value, "Distance")
                    minutes = _parse_optional_int(minutes_field.value, "Minutes")
                    seconds = _parse_optional_int(seconds_field.value, "Seconds")

                    if minutes == 0 and seconds == 0:
                        raise ValueError("Duration is required")
                    if seconds >= 60:
                        raise ValueError("Seconds must be between 0-59")

                    total_seconds = (minutes * 60) + seconds

                    await log_set(
                        exercise.get("name"),
                        current_set,
                        distance_km,
                        total_seconds,
                        None,
                        card_index,
                        tracking_type
                    )
                elif tracking_type == "distance_only":
                    distance_km = _parse_required_float(distance_field.value, "Distance")

                    await log_set(
                        exercise.get("name"),
                        current_set,
                        distance_km,
                        None,
                        None,
                        card_index,
                        tracking_type
                    )
                else:
                    raise ValueError("Unsupported tracking type")
            except ValueError as ve:
                page.snack_bar = ft.SnackBar(
                    content=ft.Text(str(ve)),
                    bgcolor=ft.Colors.RED_700,
                )
                page.snack_bar.open = True
                page.update()

        log_button = ft.ElevatedButton(
            "Log",
            on_click=handle_log,
            bgcolor=ft.Colors.ORANGE_700,
            color=ft.Colors.WHITE,
            height=50,
        )

        if tracking_type == "weight_reps":
            return ft.Row(
                [weight_field, reps_field, rpe_dropdown, log_button],
                spacing=8,
                wrap=True,
            )
        if tracking_type == "reps_only":
            return ft.Row(
                [reps_field, rpe_dropdown, log_button],
                spacing=8,
                wrap=True,
            )
        if tracking_type == "duration":
            return ft.Row(
                [minutes_field, seconds_field, log_button],
                spacing=8,
                wrap=True,
            )
        if tracking_type == "distance_duration":
            return ft.Row(
                [distance_field, minutes_field, seconds_field, log_button],
                spacing=8,
                wrap=True,
            )
        if tracking_type == "distance_only":
            return ft.Row(
                [distance_field, log_button],
                spacing=8,
                wrap=True,
            )

        return ft.Row([log_button], spacing=8, wrap=True)

    # ========================================
    # Helper: Create Exercise Card
    # ========================================
    def create_exercise_card_content(card_index: int):
        """Create exercise card UI"""
        exercise_data = exercise_cards[card_index]
        exercise = exercise_data["exercise"]
        current_set = exercise_data["current_set"]
        total_sets = exercise.get("sets", 3)
        tracking_type = (exercise.get("tracking_type") or "weight_reps").lower()
        target_reps = exercise.get("target_reps", exercise.get("reps"))
        header_detail = f"{total_sets} sets"
        if tracking_type in ("weight_reps", "reps_only") and target_reps is not None:
            try:
                reps_value = int(target_reps)
            except (TypeError, ValueError):
                reps_value = target_reps
            header_detail = f"{total_sets}x{reps_value}"

        # Header
        header = ft.Row(
            [
                ft.Text(
                    exercise.get("name", "Exercise"),
                    size=18,
                    weight=ft.FontWeight.BOLD,
                ),
                ft.Text(
                    header_detail,
                    size=14,
                    color=ft.Colors.GREY_400,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )

        # Previous performance (if available)
        previous_perf = _format_previous_performance(
            exercise.get("previous_performance"),
            tracking_type
        )
        prev_text = None
        if previous_perf:
            prev_text = ft.Text(
                previous_perf,
                size=12,
                color=ft.Colors.GREY_400,
                italic=True,
            )

        # Set tracking indicators
        set_indicators = []
        for i in range(1, total_sets + 1):
            if i < current_set:
                # Completed set - green checkmark
                set_indicators.append(
                    ft.Icon(ft.Icons.CHECK_CIRCLE, size=24, color=ft.Colors.GREEN_700)
                )
            elif i == current_set:
                # Current set - orange dot
                set_indicators.append(
                    ft.Icon(ft.Icons.CIRCLE, size=24, color=ft.Colors.ORANGE_700)
                )
            else:
                # Future set - grey outlined circle
                set_indicators.append(
                    ft.Icon(ft.Icons.CIRCLE_OUTLINED, size=24, color=ft.Colors.GREY_600)
                )

        set_row = ft.Row(set_indicators, spacing=8)

        # Input fields (only show if not all sets complete)
        input_section = None
        if current_set <= total_sets:
            input_section = _build_input_row(
                exercise,
                exercise_data,
                tracking_type,
                current_set,
                card_index
            )
        else:
            # All sets complete
            input_section = ft.Text(
                "All sets complete!",
                size=16,
                color=ft.Colors.GREEN_700,
                weight=ft.FontWeight.BOLD,
            )

        # Build card content
        card_content = [header]
        if prev_text:
            card_content.append(prev_text)
        card_content.append(ft.Divider(height=10, color=ft.Colors.TRANSPARENT))
        card_content.append(set_row)
        card_content.append(ft.Divider(height=10, color=ft.Colors.TRANSPARENT))
        card_content.append(input_section)

        # Instruction (always show for cardio)
        instruction = exercise.get("instruction")
        cardio_types = {"duration", "distance_duration", "distance_only"}
        if not instruction and tracking_type in cardio_types:
            instruction = "Target: steady effort."
        if instruction:
            card_content.append(ft.Divider(height=10, color=ft.Colors.TRANSPARENT))
            card_content.append(
                ft.Text(
                    f"💡 {instruction}",
                    size=12,
                    color=ft.Colors.AMBER_300,
                    italic=True,
                )
            )

        # Notes (if available)
        notes = exercise.get("notes")
        if notes:
            card_content.append(ft.Divider(height=10, color=ft.Colors.TRANSPARENT))
            card_content.append(
                ft.Text(
                    f"💡 {notes}",
                    size=12,
                    color=ft.Colors.BLUE_300,
                    italic=True,
                )
            )

        return ft.Column(card_content, spacing=8)

    # ========================================
    # Fetch Workout Data
    # ========================================
    async def fetch_workout():
        """Fetch workout session data"""
        nonlocal workout_data, exercise_cards

        result, error = await api_client.get_session(
            user_id=state.user_id,
            workout_date=workout_date
        )

        if error or not result:
            error_container.visible = True
            loading_container.visible = False
            page.update()
            return

        workout_data = result
        workout_plan = workout_data.get("workout_plan", {})
        exercises = workout_plan.get("exercises", [])

        # Create exercise cards
        for i, exercise in enumerate(exercises):
            card_data = {
                "exercise": exercise,
                "current_set": 1,
                "container": ft.Container(),
            }
            exercise_cards.append(card_data)

        # Build card UI
        for i in range(len(exercise_cards)):
            card = exercise_cards[i]
            card["container"].content = create_exercise_card_content(i)
            card["container"].padding = 16
            card["container"].bgcolor = ft.Colors.GREY_900
            card["container"].border_radius = 12
            card["container"].border = ft.border.all(1, ft.Colors.GREY_700)

        # Update exercise list
        exercise_list_column.controls.clear()
        for card in exercise_cards:
            exercise_list_column.controls.append(card["container"])

        loading_container.visible = False
        content_container.visible = True
        page.update()

    # ========================================
    # Navigation
    # ========================================
    def go_back(e):
        """Return to calendar"""
        nonlocal rest_timer_running

        # Cancel any running timers to prevent session errors
        rest_timer_running = False

        state.navigate_to("calendar")
        from app_frontend.views.calendar import calendar_view
        page.controls.clear()
        page.add(calendar_view(page, state, storage, api_client))
        page.update()

    def finish_workout(e):
        """Finish workout and mark as completed"""
        import asyncio
        async def complete_and_navigate():
            nonlocal rest_timer_running

            # Cancel any running timers to prevent session errors
            rest_timer_running = False

            # Mark session as completed in backend
            try:
                # Call backend to mark session complete
                import httpx
                async with httpx.AsyncClient(timeout=10.0) as client:
                    await client.post(
                        f"{api_client.base_url}/complete_session",
                        json={"session_id": session_id}
                    )
            except Exception:
                # Silently fail - user experience is more important
                pass

            # Refetch workout data to get latest logged sets
            fresh_data, error = await api_client.get_session(
                user_id=state.user_id,
                workout_date=workout_date
            )

            # Calculate workout stats
            total_volume = 0.0
            sets_completed = 0
            duration_seconds = 0

            if fresh_data:
                # Get logged sets from fresh data
                logged_sets = fresh_data.get("logged_sets", [])
                sets_completed = len(logged_sets)

                # Calculate total volume (weight * reps) with explicit type conversion
                for log in logged_sets:
                    weight_value = log.get("weight_kg")
                    reps_value = log.get("reps")
                    weight = float(weight_value) if weight_value is not None else 0.0
                    reps = int(reps_value) if reps_value is not None else 0
                    total_volume += weight * reps

                # Calculate duration (if session has started_at)
                # Duration calculation is optional for MVP - we'll use 0 for now
                # In future, we could calculate from session start time

            stats = {
                "total_volume": total_volume,
                "sets_completed": sets_completed,
                "duration_seconds": duration_seconds,
            }

            # Navigate to summary view
            state.navigate_to("summary")
            from app_frontend.views.summary import summary_view
            page.controls.clear()
            page.add(summary_view(page, state, storage, api_client, session_id, workout_date, stats))
            page.update()

        page.run_task(complete_and_navigate)

    # ========================================
    # UI Components
    # ========================================

    # Header
    session_summary = {}
    split_name = "Workout"
    date_str = workout_date.strftime("%a, %d %b")

    header = ft.Container(
        content=ft.Row(
            [
                ft.IconButton(
                    icon=ft.Icons.ARROW_BACK,
                    on_click=go_back,
                ),
                ft.Column(
                    [
                        ft.Text(
                            split_name,
                            size=24,
                            weight=ft.FontWeight.BOLD,
                        ),
                        ft.Text(
                            date_str,
                            size=14,
                            color=ft.Colors.GREY_400,
                        ),
                    ],
                    spacing=4,
                    expand=True,
                ),
            ],
            spacing=8,
        ),
        padding=16,
        bgcolor=ft.Colors.GREY_900,
    )

    # Rest timer quick-select buttons
    def create_rest_button(seconds: int, is_recommended: bool = False):
        """Create a rest timer quick-select button"""
        label = f"{seconds}s"
        if is_recommended:
            label += " ⭐"

        return ft.ElevatedButton(
            label,
            on_click=lambda e: adjust_rest_timer(seconds),
            bgcolor=ft.Colors.BLUE_700 if is_recommended else ft.Colors.GREY_700,
            color=ft.Colors.WHITE,
            height=40,
        )

    rest_timer_buttons = ft.Row(
        [
            create_rest_button(60),
            create_rest_button(90),
            create_rest_button(120),
        ],
        spacing=10,
        alignment=ft.MainAxisAlignment.CENTER,
        visible=False,
    )

    # Rest timer container
    rest_timer_container = ft.Container(
        content=ft.Column(
            [
                rest_timer_text,
                rest_timer_buttons,
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=20,
        bgcolor=ft.Colors.GREY_800,
        border_radius=8,
    )

    # Exercise list
    exercise_list_column = ft.Column([], spacing=16, scroll=ft.ScrollMode.AUTO)

    # Finish button
    finish_button = ft.ElevatedButton(
        "Finish Workout",
        on_click=finish_workout,
        bgcolor=ft.Colors.GREEN_700,
        color=ft.Colors.WHITE,
        width=300,
        height=50,
    )

    # Content container
    content_container = ft.Container(
        content=ft.Column(
            [
                header,
                rest_timer_container,
                ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
                exercise_list_column,
                ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
                ft.Row(
                    [finish_button],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                ft.Container(height=20),
            ],
            spacing=16,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=16,
        expand=True,
        visible=False,
    )

    # Loading container
    loading_container = ft.Container(
        content=ft.Column(
            [
                ft.ProgressRing(),
                ft.Text("Loading workout...", size=16),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        expand=True,
        visible=True,
    )

    # Error container
    error_container = ft.Container(
        content=ft.Column(
            [
                ft.Icon(ft.Icons.ERROR_OUTLINE, size=64, color=ft.Colors.RED_700),
                ft.Text("Failed to load workout", size=18),
                ft.ElevatedButton("Back to Calendar", on_click=go_back),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=20,
        ),
        expand=True,
        visible=False,
    )

    # Fetch workout data on load
    page.run_task(fetch_workout)

    # Update header with actual data after fetch
    async def update_header():
        await asyncio.sleep(0.5)  # Wait for fetch to complete
        if workout_data:
            session_summary = workout_data.get("session", {})
            workout_plan = workout_data.get("workout_plan", {})
            header.content.controls[1].controls[0].value = workout_plan.get("split_name", "Workout")
            page.update()

    page.run_task(update_header)

    return ft.Container(
        content=ft.Stack(
            [
                content_container,
                loading_container,
                error_container,
            ]
        ),
        expand=True,
    )
