"""
Onboarding View - v2.0 Multi-Step Wizard

Dynamic branching onboarding that adapts to athlete type.
Collects v2.0 data: GoalType, ExperienceLevel, SeasonPhase, equipment_profile.
"""

import flet as ft
from shared.schemas import GoalType, ExperienceLevel, SeasonPhase


def onboarding_view(page: ft.Page, state, storage, api_client):
    """
    v2.0 Multi-Step Wizard Onboarding.

    Step 1: Identity & Goal (Name, Age, Weight, Experience, Primary Goal)
    Step 2: Context (Dynamic based on goal - lifting stats, running stats, or season phase)
    Step 3: Constraints & Equipment (Equipment selection)

    Args:
        page: Flet page object
        state: AppState instance
        storage: StorageManager instance
        api_client: APIClient instance

    Returns:
        Flet Container with wizard UI
    """

    # ========================================
    # Wizard State
    # ========================================
    current_step = 1
    total_steps = 3

    # Form data storage
    form_data = {
        # Step 1
        "name": "",
        "age": None,
        "weight_kg": None,
        "experience_level": ExperienceLevel.BEGINNER,
        "goal_type": GoalType.GENERAL,

        # Step 2 (dynamic)
        "bench_press_kg": None,
        "squat_kg": None,
        "five_k_time_minutes": None,
        "longest_run_km": None,
        "season_phase": SeasonPhase.GENERAL,
        "target_sessions_per_week": 3,
        "upper_push_level": 1,
        "upper_pull_level": 1,
        "squat_level": 1,
        "hinge_level": 1,
        "aerobic_level": 1,
        "anaerobic_level": 1,

        # Step 3
        "equipment_list": [],
        "injuries": [],
    }

    # ========================================
    # Step 1: Identity & Goal
    # ========================================

    name_field = ft.TextField(
        label="Name",
        hint_text="Enter your name",
        autofocus=True,
        text_size=16,
        height=60,
    )

    age_field = ft.TextField(
        label="Age",
        hint_text="e.g., 25",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_size=16,
        height=60,
    )

    weight_field = ft.TextField(
        label="Weight (kg)",
        hint_text="e.g., 75",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_size=16,
        height=60,
    )

    # Primary Goal dropdown
    goal_dropdown = ft.Dropdown(
        label="Primary Goal",
        hint_text="Select your main training goal",
        options=[
            ft.dropdown.Option("strength", "Strength"),
            ft.dropdown.Option("hypertrophy", "Hypertrophy (Muscle Building)"),
            ft.dropdown.Option("endurance", "Endurance (Running/Cardio)"),
            ft.dropdown.Option("hybrid", "Hybrid (Strength + Endurance)"),
            ft.dropdown.Option("sport_performance", "Sport Performance"),
            ft.dropdown.Option("weight_loss", "Weight Loss"),
            ft.dropdown.Option("general", "General Fitness"),
        ],
        value="general",
        text_size=16,
        width=350,
    )

    sessions_value_text = ft.Text(
        "3 sessions/week",
        size=16,
        weight=ft.FontWeight.BOLD,
        color=ft.Colors.BLUE_700
    )

    def on_sessions_change(e):
        value = int(e.control.value)
        form_data["target_sessions_per_week"] = value
        sessions_value_text.value = f"{value} sessions/week"
        page.update()

    sessions_slider = ft.Slider(
        min=1,
        max=7,
        divisions=6,
        value=3,
        label="{value}",
        on_change=on_sessions_change,
    )

    step1_container = ft.Container(
        content=ft.Column(
            [
                ft.Text("Step 1: Who Are You?", size=24, weight=ft.FontWeight.BOLD),
                ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
                name_field,
                age_field,
                weight_field,
                ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
                goal_dropdown,
                ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
                ft.Text("Weekly Training Frequency", size=18, weight=ft.FontWeight.BOLD),
                sessions_value_text,
                sessions_slider,
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=20,
        visible=True,
    )

    # ========================================
    # Step 2: Context (Dynamic Branching)
    # ========================================

    # Scenario A: Lifters (Strength/Hypertrophy)
    bench_field = ft.TextField(
        label="Est. Bench Press 1RM (kg, optional)",
        hint_text="e.g., 80",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_size=16,
        height=60,
    )

    squat_field = ft.TextField(
        label="Est. Squat 1RM (kg, optional)",
        hint_text="e.g., 120",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_size=16,
        height=60,
    )

    lifter_context = ft.Column(
        [
            ft.Text(
                "Help us calibrate your starting weights:",
                size=16,
                color=ft.Colors.GREY_400,
            ),
            ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
            bench_field,
            squat_field,
        ],
        spacing=10,
    )

    # Scenario B: Runners (Endurance/Hybrid)
    five_k_field = ft.TextField(
        label="Best 5K Time (mm:ss, optional)",
        hint_text="e.g., 25:30",
        text_size=16,
        height=60,
    )

    longest_run_field = ft.TextField(
        label="Longest Run Distance (km, optional)",
        hint_text="e.g., 10",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_size=16,
        height=60,
    )

    runner_context = ft.Column(
        [
            ft.Text(
                "Tell us about your running background:",
                size=16,
                color=ft.Colors.GREY_400,
            ),
            ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
            five_k_field,
            longest_run_field,
        ],
        spacing=10,
    )

    # Scenario C: Athletes (Sport Performance)
    season_dropdown = ft.Dropdown(
        label="Current Season Phase",
        hint_text="Select your training phase",
        options=[
            ft.dropdown.Option("off_season", "Off-Season"),
            ft.dropdown.Option("pre_season", "Pre-Season"),
            ft.dropdown.Option("in_season", "In-Season"),
            ft.dropdown.Option("post_season", "Post-Season"),
            ft.dropdown.Option("general", "General/Year-Round"),
        ],
        value="general",
        text_size=16,
        width=350,
    )

    athlete_context = ft.Column(
        [
            ft.Text(
                "What phase of your season are you in?",
                size=16,
                color=ft.Colors.GREY_400,
            ),
            ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
            season_dropdown,
        ],
        spacing=10,
    )

    # Calibration Phase (Athlete DNA)
    pushups_field = ft.TextField(
        label="How many strict push-ups can you do?",
        hint_text="e.g., 20",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_size=16,
        height=60,
    )

    pullups_dropdown = ft.Dropdown(
        label="Can you do strict pull-ups?",
        options=[
            ft.dropdown.Option("none", "None"),
            ft.dropdown.Option("1-3", "1-3 reps"),
            ft.dropdown.Option("4-8", "4-8 reps"),
            ft.dropdown.Option("9-15", "9-15 reps"),
            ft.dropdown.Option("15+", "15+ reps"),
        ],
        value="none",
        text_size=16,
        width=350,
    )

    squat_experience_dropdown = ft.Dropdown(
        label="What best describes your squat experience?",
        options=[
            ft.dropdown.Option("bodyweight", "I only do bodyweight"),
            ft.dropdown.Option("goblet", "I use dumbbells / goblet squats"),
            ft.dropdown.Option("barbell_bw", "I use a barbell (up to bodyweight)"),
            ft.dropdown.Option("barbell_over_bw", "I squat more than my bodyweight"),
            ft.dropdown.Option("competitive", "I am a competitive lifter"),
        ],
        value="bodyweight",
        text_size=16,
        width=350,
    )

    cardio_distance_dropdown = ft.Dropdown(
        label="What distance can you run comfortably without stopping?",
        options=[
            ft.dropdown.Option("lt1k", "< 1km / I don't run"),
            ft.dropdown.Option("3k", "3km"),
            ft.dropdown.Option("5k", "5km"),
            ft.dropdown.Option("10k", "10km"),
            ft.dropdown.Option("half", "Half Marathon+"),
        ],
        value="lt1k",
        text_size=16,
        width=350,
    )

    calibration_context = ft.Column(
        [
            ft.Text(
                "Calibration Phase: Help us map your Athlete DNA.",
                size=16,
                color=ft.Colors.GREY_400,
            ),
            ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
            pushups_field,
            pullups_dropdown,
            squat_experience_dropdown,
            cardio_distance_dropdown,
        ],
        spacing=10,
    )

    # Dynamic context container (will be populated based on goal)
    dynamic_context = ft.Container(
        content=ft.Column([], spacing=10),
        padding=0,
    )

    step2_container = ft.Container(
        content=ft.Column(
            [
                ft.Text("Step 2: Your Context", size=24, weight=ft.FontWeight.BOLD),
                ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
                dynamic_context,
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=20,
        visible=False,
    )

    # ========================================
    # Step 3: Equipment
    # ========================================

    # v2.0 Equipment options (expanded for diverse athletes)
    equipment_options = [
        # Traditional strength equipment
        "Barbell",
        "Dumbbells",
        "Bench",
        "Pull-up Bar",
        "Machines",
        "Plyo Box",
        "Full Gym",

        # Endurance equipment
        "Treadmill",
        "Track",
        "Open Field",
        "Stationary Bike",

        # Bodyweight
        "Bodyweight Only",
    ]

    equipment_checkboxes = {}
    equipment_ui_list = []

    for item in equipment_options:
        checkbox = ft.Checkbox(label=item, value=False)
        equipment_checkboxes[item] = checkbox
        equipment_ui_list.append(checkbox)

    step3_container = ft.Container(
        content=ft.Column(
            [
                ft.Text("Step 3: Available Equipment", size=24, weight=ft.FontWeight.BOLD),
                ft.Text(
                    "Select all that apply:",
                    size=14,
                    color=ft.Colors.GREY_400,
                ),
                ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
                ft.Column(
                    equipment_ui_list,
                    spacing=5,
                    scroll=ft.ScrollMode.AUTO,
                ),
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        ),
        padding=20,
        visible=False,
    )

    # ========================================
    # Navigation & Validation
    # ========================================

    error_text = ft.Text("", color=ft.Colors.RED, size=14, visible=False)
    loading_indicator = ft.ProgressRing(visible=False)

    def update_step_visibility():
        """Update which step is visible"""
        nonlocal current_step
        step1_container.visible = (current_step == 1)
        step2_container.visible = (current_step == 2)
        step3_container.visible = (current_step == 3)

        # Update navigation buttons
        back_button.visible = (current_step > 1)
        next_button.visible = (current_step < total_steps)
        submit_button.visible = (current_step == total_steps)

        # Update progress indicator
        progress_text.value = f"Step {current_step} of {total_steps}"

        page.update()

    def update_step2_content():
        """Update Step 2 content based on selected goal"""
        goal = goal_dropdown.value

        if goal in ["strength", "hypertrophy"]:
            dynamic_context.content = ft.Column(
                [calibration_context, ft.Divider(height=10, color=ft.Colors.TRANSPARENT), lifter_context],
                spacing=10,
            )
        elif goal in ["endurance", "hybrid"]:
            dynamic_context.content = ft.Column(
                [calibration_context, ft.Divider(height=10, color=ft.Colors.TRANSPARENT), runner_context],
                spacing=10,
            )
        elif goal == "sport_performance":
            dynamic_context.content = ft.Column(
                [calibration_context, ft.Divider(height=10, color=ft.Colors.TRANSPARENT), athlete_context],
                spacing=10,
            )
        else:
            # General/Weight Loss - minimal context
            dynamic_context.content = ft.Column(
                [
                    calibration_context,
                    ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
                    ft.Text(
                        "We'll create a balanced program tailored to your goal.",
                        size=16,
                        color=ft.Colors.GREY_400,
                    ),
                ],
                spacing=10,
            )

        page.update()

    def validate_step1():
        """Validate Step 1 inputs"""
        error_text.visible = False

        if not name_field.value or name_field.value.strip() == "":
            error_text.value = "Name is required"
            error_text.visible = True
            page.update()
            return False

        # Store Step 1 data
        form_data["name"] = name_field.value.strip()

        if age_field.value:
            try:
                form_data["age"] = int(age_field.value)
            except ValueError:
                error_text.value = "Age must be a valid number"
                error_text.visible = True
                page.update()
                return False

        if weight_field.value:
            try:
                form_data["weight_kg"] = float(weight_field.value)
            except ValueError:
                error_text.value = "Weight must be a valid number"
                error_text.visible = True
                page.update()
                return False

        # Store goal type
        goal_value = goal_dropdown.value
        for goal_type in GoalType:
            if goal_type.value == goal_value:
                form_data["goal_type"] = goal_type
                break

        return True

    def validate_step2():
        """Validate and store Step 2 inputs"""
        goal = goal_dropdown.value

        # Calibration: Push-ups
        pushups_value = 0
        if pushups_field.value and pushups_field.value.strip():
            try:
                pushups_value = int(pushups_field.value.strip())
            except ValueError:
                pushups_value = 0

        if pushups_value <= 5:
            upper_push_level = 1
        elif pushups_value <= 15:
            upper_push_level = 2
        elif pushups_value <= 30:
            upper_push_level = 3
        elif pushups_value <= 50:
            upper_push_level = 4
        else:
            upper_push_level = 5

        pullup_map = {
            "none": 1,
            "1-3": 2,
            "4-8": 3,
            "9-15": 4,
            "15+": 5,
        }
        upper_pull_level = pullup_map.get(pullups_dropdown.value or "none", 1)

        squat_map = {
            "bodyweight": 1,
            "goblet": 2,
            "barbell_bw": 3,
            "barbell_over_bw": 4,
            "competitive": 5,
        }
        squat_level = squat_map.get(squat_experience_dropdown.value or "bodyweight", 1)

        cardio_map = {
            "lt1k": 1,
            "3k": 2,
            "5k": 3,
            "10k": 4,
            "half": 5,
        }
        aerobic_level = cardio_map.get(cardio_distance_dropdown.value or "lt1k", 1)

        form_data["upper_push_level"] = upper_push_level
        form_data["upper_pull_level"] = upper_pull_level
        form_data["squat_level"] = squat_level
        form_data["hinge_level"] = squat_level
        form_data["aerobic_level"] = aerobic_level
        form_data["anaerobic_level"] = max(upper_push_level, upper_pull_level, squat_level)

        avg_level = (upper_push_level + upper_pull_level + squat_level + aerobic_level) / 4.0
        if avg_level < 1.5:
            form_data["experience_level"] = ExperienceLevel.BEGINNER
        elif avg_level < 2.5:
            form_data["experience_level"] = ExperienceLevel.INTERMEDIATE
        elif avg_level < 3.5:
            form_data["experience_level"] = ExperienceLevel.ADVANCED
        else:
            form_data["experience_level"] = ExperienceLevel.ELITE

        # Store optional metrics
        if goal in ["strength", "hypertrophy"]:
            if bench_field.value:
                try:
                    form_data["bench_press_kg"] = float(bench_field.value)
                except ValueError:
                    pass

            if squat_field.value:
                try:
                    form_data["squat_kg"] = float(squat_field.value)
                except ValueError:
                    pass

        elif goal in ["endurance", "hybrid"]:
            if five_k_field.value:
                # Store as string for now (could parse mm:ss later)
                form_data["five_k_time_minutes"] = five_k_field.value

            if longest_run_field.value:
                try:
                    form_data["longest_run_km"] = float(longest_run_field.value)
                except ValueError:
                    pass

        elif goal == "sport_performance":
            season_value = season_dropdown.value
            for phase in SeasonPhase:
                if phase.value == season_value:
                    form_data["season_phase"] = phase
                    break

        return True

    def go_next(e):
        """Navigate to next step"""
        nonlocal current_step

        # Validate current step
        if current_step == 1:
            if not validate_step1():
                return
            # Update Step 2 content based on goal
            update_step2_content()
        elif current_step == 2:
            if not validate_step2():
                return

        current_step += 1
        update_step_visibility()

    def go_back(e):
        """Navigate to previous step"""
        nonlocal current_step
        error_text.visible = False
        current_step -= 1
        update_step_visibility()

    async def handle_submit(e):
        """Submit onboarding data to backend"""
        error_text.visible = False

        # Gather selected equipment
        selected_equipment = [
            item for item, checkbox in equipment_checkboxes.items()
            if checkbox.value
        ]
        form_data["equipment_list"] = selected_equipment

        # Show loading state
        submit_button.disabled = True
        loading_indicator.visible = True
        page.update()

        # Build equipment_profile (v2.0 tags)
        equipment_profile = []
        if "Full Gym" in selected_equipment:
            equipment_profile.append("gym_full")
        if "Treadmill" in selected_equipment:
            equipment_profile.append("treadmill")
        if "Track" in selected_equipment or "Open Field" in selected_equipment:
            equipment_profile.append("track")
        if "Plyo Box" in selected_equipment:
            equipment_profile.append("plyo_box")

        # Build OnboardingRequest payload
        onboard_data = {
            "name": form_data["name"],
            "age": form_data["age"],
            "weight_kg": form_data["weight_kg"],

            # v2.0 fields (convert enums to lowercase string values)
            "goal_type": form_data["goal_type"].value,
            "experience_level": form_data["experience_level"].value,
            "season_phase": form_data["season_phase"].value,
            "equipment_profile": equipment_profile,
            "upper_push_level": form_data["upper_push_level"],
            "upper_pull_level": form_data["upper_pull_level"],
            "squat_level": form_data["squat_level"],
            "hinge_level": form_data["hinge_level"],
            "aerobic_level": form_data["aerobic_level"],
            "anaerobic_level": form_data["anaerobic_level"],

            # Legacy fields for backwards compatibility
            "equipment_list": selected_equipment,
            "goals": {
                "primary_goals": [form_data["goal_type"].value.replace("_", " ").title()],
                "target_sessions_per_week": form_data.get("target_sessions_per_week"),
                # Store optional metrics in goals dict for now
                "bench_press_kg": form_data.get("bench_press_kg"),
                "squat_kg": form_data.get("squat_kg"),
                "five_k_time": form_data.get("five_k_time_minutes"),
                "longest_run_km": form_data.get("longest_run_km"),
            },
            "injuries": form_data["injuries"],
        }

        # Call API
        result, error = await api_client.onboard_user(onboard_data)

        # Hide loading state
        submit_button.disabled = False
        loading_indicator.visible = False

        if error:
            # Show error
            error_text.value = f"Error: {error}"
            error_text.visible = True
            page.update()
        else:
            # Success - save user_id and navigate
            user_id = result.get("user_id")
            user_name = form_data["name"]

            # Update state
            state.set_user(user_id, user_name)

            # Cache user data for settings view
            user_cache = {
                "user_id": user_id,
                "name": user_name,
                "age": form_data.get("age"),
                "weight_kg": form_data.get("weight_kg"),
                "equipment_list": selected_equipment,
                "goals": onboard_data["goals"],
                "injuries": form_data["injuries"],
            }
            storage.save_user_data(user_cache)

            # Show success message
            page.snack_bar = ft.SnackBar(
                content=ft.Text(f"Welcome, {user_name}! Your training plan is ready."),
                bgcolor=ft.Colors.GREEN_700,
            )
            page.snack_bar.open = True
            page.update()

            # Navigate to calendar after brief delay
            import asyncio
            await asyncio.sleep(1)
            state.navigate_to("calendar")

            # Re-render to show calendar
            from app_frontend.views.calendar import calendar_view
            page.controls.clear()
            page.add(calendar_view(page, state, storage, api_client))
            page.update()

    # ========================================
    # Navigation Buttons
    # ========================================

    back_button = ft.OutlinedButton(
        "Back",
        on_click=go_back,
        visible=False,
        width=120,
        height=50,
    )

    next_button = ft.ElevatedButton(
        "Next",
        on_click=go_next,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.BLUE_700,
        ),
        width=150,
        height=50,
    )

    submit_button = ft.ElevatedButton(
        "Build My Plan",
        on_click=handle_submit,
        style=ft.ButtonStyle(
            color=ft.Colors.WHITE,
            bgcolor=ft.Colors.GREEN_700,
        ),
        width=200,
        height=50,
        visible=False,
    )

    # ========================================
    # Progress Indicator
    # ========================================

    progress_text = ft.Text(
        f"Step {current_step} of {total_steps}",
        size=14,
        color=ft.Colors.GREY_400,
    )

    # ========================================
    # Build Complete View
    # ========================================

    return ft.Container(
        content=ft.Column(
            [
                # Header
                ft.Container(
                    content=ft.Text(
                        "Welcome to IronOS",
                        size=32,
                        weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    padding=ft.padding.only(top=20, bottom=10),
                ),
                progress_text,

                ft.Divider(height=10, color=ft.Colors.TRANSPARENT),

                # Step containers
                step1_container,
                step2_container,
                step3_container,

                ft.Divider(height=20, color=ft.Colors.TRANSPARENT),

                # Error message
                error_text,

                # Navigation buttons
                ft.Row(
                    [
                        back_button,
                        next_button,
                        submit_button,
                        loading_indicator,
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=20,
                ),

                ft.Container(height=20),  # Bottom padding
            ],
            spacing=10,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=20,
        expand=True,
    )
