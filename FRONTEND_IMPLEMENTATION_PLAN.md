# IronOS Frontend Implementation Plan

## Architecture Decisions

### User Management
- **Single User Mode**: Assume `user_id=1` for MVP
- **Launch Logic**:
  - Check if user exists via health check + attempt to fetch user data
  - If user doesn't exist (404) → Onboarding View
  - If user exists (200) → Calendar View
- **Reset Profile**: Add Settings view with "Reset Profile" button that clears user_id=1

### Offline & Connectivity
- **Startup Without Backend**: Critical requirement. Load last cached `current_week_plan.json` from local storage
- **Offline Indicator**: Show small banner when backend unreachable
- **Mid-Session Disconnect**: Queue logs to `pending_logs` list. Retry sync every 30s or on next launch
- **Never Block User**: User can always log sets, even offline

### Workout Generation
- **On-Demand Only**: No auto-generation. Show "Generate Workout" button when date is selected
- **Rationale**: AI needs yesterday's actual performance for accurate progressive overload
- **Regeneration**: Allow users to regenerate/overwrite existing workout plans

### Calendar & Navigation
- **Infinite Scroll**: Backward (unlimited history), Forward (+7 days max)
- **Auto-Center**: Always scroll to "Today" on startup
- **Virtual Scrolling**: Load dates dynamically as user scrolls

### Desktop Simulation
- **Mobile-Strict**: Force window to iPhone dimensions (390x844 pixels)
- **Non-Resizable**: Disable window resizing to enforce mobile-first design
- **Immediate Touch Target Validation**: Design for small screens from day 1

### State Persistence (Critical)
Frontend must persist locally:
- `user_id` (SharedPreferences/client storage)
- `current_week_cache.json` (last fetched workout plans)
- `pending_logs.json` (unsynced exercise logs)
- **Goal**: App crash or phone death = user reopens exactly where they left off

### Backend Dependencies
- **New Endpoint Needed**: `GET /user/{user_id}` to check if user exists
- **Exercise Schema Enhancement**: Each exercise needs `previous_performance` field (e.g., "Last: 95kg x 5 @ RPE 8")
- **Frontend Responsibility**: Just render `previous_performance` string from backend

---

## Development Strategy

### Testing Workflow
1. **Phase 1: Desktop Development** - Develop and test using Flet desktop mode on macOS
2. **Phase 2: Web Testing** - Test responsive layouts in browser mode
3. **Phase 3: Mobile Deployment** - Deploy to iPhone for final testing

### Running the App During Development

```bash
# Desktop mode (native window - best for development)
python app_frontend/main.py

# Force mobile dimensions (390x844)
python app_frontend/main.py --window-width=390 --window-height=844

# Web mode (browser-based - good for responsive testing)
flet run --web app_frontend/main.py

# Mobile deployment (later phase)
flet build ipa app_frontend/main.py
```

---

## Architecture Overview

### Component Structure
```
app_frontend/
├── main.py                 # App entry point & routing
├── config.py              # Frontend configuration (API base URL)
├── api_client.py          # HTTP client for backend API
├── state.py               # Global app state management
├── storage.py             # Local persistence (cache, pending logs)
└── views/
    ├── onboarding.py      # User profile creation
    ├── calendar.py        # Infinite scroll calendar
    ├── workout.py         # Active workout session
    ├── summary.py         # Post-workout summary
    └── settings.py        # Settings & reset profile
```

### State Management
- **Persistent State** (survives app restart):
  - `user_id` → Local storage
  - `current_week_cache` → Cached workout plans (JSON)
  - `pending_logs` → Unsynced exercise logs (JSON array)
- **Session State** (in-memory):
  - Current workout session (session_id, date)
  - Active exercise index
  - Rest timer state
- **Navigation State**:
  - Current view
  - Navigation stack for back button
- **API State**:
  - Online/offline status
  - Loading indicators
  - Error messages

---

## Implementation Phases

### Phase 1: App Shell & API Client
**Goal**: Create the foundation for the app with routing and API communication

#### 1.1 API Client (`api_client.py`)
- HTTP client wrapper using `httpx`
- Methods for all backend endpoints:
  - `health_check()` → GET /health
  - `check_user_exists(user_id)` → GET /user/{user_id} (NEW ENDPOINT NEEDED)
  - `onboard_user(data)` → POST /onboard
  - `generate_session(user_id, date)` → POST /generate_session
  - `log_set(data)` → POST /log_set
  - `get_session(user_id, date)` → POST /get_session
- **Offline handling**:
  - Wrap all API calls with try/except for connection errors
  - Return cached data when offline
  - Queue writes (log_set) to pending_logs
- Error handling and timeout configuration (120s for LLM calls)
- Loading state management

#### 1.2 Local Storage (`storage.py`)
- **Persistent key-value store** using Flet `client_storage`
- Methods:
  - `save_user_id(user_id)` / `get_user_id()`
  - `save_workout_cache(date, workout_data)` / `get_workout_cache(date)`
  - `add_pending_log(log_data)` / `get_pending_logs()` / `clear_pending_log(log_id)`
- **Sync manager**:
  - Background task that retries pending_logs every 30s
  - Clears successfully synced logs from queue

#### 1.3 Configuration (`config.py`)
- API base URL configuration (default: http://localhost:8000)
- Theme settings (dark mode, high contrast)
- Mobile window dimensions (390x844)
- Timeout settings

#### 1.4 App State (`state.py`)
- User session management (user_id, logged in state)
- Current workout session tracking (session_id, date, active_exercise_index)
- Navigation stack (for back button)
- Online/offline status flag
- Global error/loading states

#### 1.5 Main Entry Point (`main.py`)
- Flet app initialization with fixed window size (390x844, non-resizable)
- Theme configuration (dark mode, Material 3)
- Route management (onboarding, calendar, workout, summary, settings)
- **Startup sequence**:
  1. Check health endpoint
  2. Load user_id from storage
  3. If user_id exists → Check user still exists in backend
  4. If yes → Calendar View
  5. If no → Onboarding View
- Navigation logic with back button support

**Testing**:
- Run in desktop mode with mobile dimensions
- Verify startup logic (with/without user)
- Test offline mode (stop backend, launch app)
- Test navigation between placeholder views

---

### Phase 2: Onboarding View
**Goal**: User profile creation with equipment and goals

#### 2.1 UI Components (`views/onboarding.py`)
- Welcome screen with app branding
- Text input for name
- Number inputs for age and weight
- Multi-select for equipment (checkboxes)
- Text area for goals
- Text area for injuries/limitations
- Large "Start Training" button

#### 2.2 Form Validation
- Required field validation (name)
- Optional field handling (age, weight)
- Equipment list building
- Goals dictionary construction

#### 2.3 API Integration
- Call `onboard_user()` API
- Handle loading state (show spinner)
- Display AI-generated training plan summary
- Navigate to calendar on success
- Error handling with user-friendly messages

#### 2.4 Design Considerations
- Large touch targets (minimum 44x44pt)
- High contrast text for visibility in gym
- Clear visual feedback for selections
- Progress indicator during AI generation

**Testing**:
- Test form validation
- Test API call with mock data
- Verify navigation to calendar after onboarding
- Test error scenarios (API down, timeout)

---

### Phase 3: Calendar View
**Goal**: Infinite scroll calendar with on-demand workout generation

#### 3.1 UI Components (`views/calendar.py`)
- Header:
  - User greeting with name
  - Offline mode indicator (if backend unreachable)
  - Settings icon (top-right) → Settings view
- **Infinite horizontal scroll**:
  - Backward: Unlimited (show all historical workouts)
  - Forward: Max +7 days from today
  - Auto-center on "Today" at startup
  - Virtual scrolling (load dates as user scrolls)
- **Day cards**:
  - Date and day name (e.g., "Mon 31")
  - Visual indicators:
    - **Today**: Highlighted border (blue)
    - **Planned**: Calendar icon + split name
    - **In Progress**: Clock icon (orange) + split name
    - **Completed**: Checkmark (green) + split name + completion %
    - **Skipped**: X icon (grey)
    - **Empty**: Dotted outline (no workout)
- **Selected date actions**:
  - If no workout → Show "Generate Workout" button
  - If workout exists → Show "Start Workout" button
  - If completed → Show "View Summary" button
- Tap day card to select date

#### 3.2 Date Management & Virtual Scrolling
- Initial load: Fetch today ± 3 days (7 total)
- Scroll left (backward): Load more historical dates dynamically
- Scroll right (forward): Stop at today +7
- Prefetch session status for visible + adjacent dates
- Cache fetched sessions in `workout_cache`

#### 3.3 API Integration
- **Fetch sessions**: Batch call `get_session()` for visible date range
- **On-demand generation**: Only when user taps "Generate Workout"
- **Offline mode**:
  - Load sessions from `workout_cache` if backend unreachable
  - Show "Offline Mode" banner
  - Disable "Generate Workout" button (can't generate offline)
- Loading states per-date (skeleton cards)

#### 3.4 Navigation
- Tap day card → Select date, show action buttons
- Tap "Start Workout" → Workout view (with session_id, date)
- Tap "View Summary" → Summary view (completed workout)
- Tap Settings icon → Settings view

**Testing**:
- Test infinite scroll (backward/forward limits)
- Test date prefetching and caching
- Test on-demand workout generation
- Test offline mode (cached sessions display)
- Verify visual indicators for all states
- Test navigation flows

---

### Phase 4: Workout View
**Goal**: Active workout session with exercise logging

#### 4.1 UI Components (`views/workout.py`)
- Header with split name and date
- Exercise list with expandable cards:
  - Exercise name (large, bold)
  - Target sets/reps from AI plan
  - AI notes/progressive overload hints
- Current exercise card (expanded):
  - Large set number indicator (Set 1/3)
  - Weight input (number pad optimized)
  - Reps input (number pad optimized)
  - RPE slider (1-10, large touch targets)
  - "Log Set" button (large, primary color)
- Rest timer:
  - Auto-start after logging set
  - AI-recommended rest time
  - Visual countdown
  - Notification when rest complete
- Progress bar (sets completed / total sets)
- "Finish Workout" button

#### 4.2 Set Logging Logic
- Validate inputs (weight, reps, RPE)
- Call `log_set()` API
- Display AI feedback in snackbar
- Update progress bar
- Start rest timer
- Auto-advance to next set

#### 4.3 Rest Timer
- Countdown display (MM:SS)
- Visual progress ring
- Audio/vibration notification on completion
- "Skip Rest" button
- "Add 30s" button

#### 4.4 Progressive Overload Display
- **Backend-provided**: Display `previous_performance` string from exercise object
- Example: "Last session: 95kg × 5 @ RPE 8"
- Highlight AI recommendations in exercise `notes` field (e.g., "Increase by 2.5kg")
- **Frontend responsibility**: Just render the strings, no calculation
- Color-coded indicators for progression status:
  - Green: Performance improving
  - Yellow: Plateau (same weight/reps)
  - Red: Regression (lighter weight/fewer reps)

#### 4.5 Navigation
- Back button (save progress)
- Finish workout → summary view

**Testing**:
- Test set logging flow
- Verify rest timer functionality
- Test progress tracking
- Test AI feedback display
- Test navigation and state persistence

---

### Phase 5: Summary View
**Goal**: Post-workout summary with AI analysis

#### 5.1 UI Components (`views/summary.py`)
- Workout completion header (checkmark, celebration)
- Summary statistics:
  - Total sets completed
  - Total volume (sets × reps × weight)
  - Workout duration
  - Average RPE
- AI-generated summary (future enhancement)
- "Back to Calendar" button

#### 5.2 Session Completion
- Mark session as COMPLETED
- Update completion timestamp
- Trigger AI summary generation (async)

#### 5.3 Data Visualization
- Bar chart of volume by exercise (optional)
- RPE distribution (optional)

**Testing**:
- Test summary calculations
- Verify session state update
- Test navigation back to calendar

---

### Phase 6: Settings View
**Goal**: App configuration and profile reset

#### 6.1 UI Components (`views/settings.py`)
- Header with "Settings" title
- User profile section:
  - Display name, age, weight
  - Display equipment list
  - Display goals
- App settings:
  - API base URL (for advanced users)
  - Theme toggle (dark/light) - future
  - High contrast toggle - future
- **Reset Profile** section:
  - Warning text explaining data loss
  - "Reset Profile" button (destructive style, red)
  - Confirmation dialog before reset

#### 6.2 Reset Profile Logic
- Show confirmation dialog: "This will delete all your data. Continue?"
- If confirmed:
  1. Call backend to delete user_id=1 (or clear all sessions)
  2. Clear all local storage (user_id, workout_cache, pending_logs)
  3. Navigate to Onboarding view
- Handle errors gracefully

#### 6.3 Navigation
- Back button → Calendar view
- After reset → Onboarding view

**Testing**:
- Test profile display
- Test reset confirmation flow
- Verify all local storage cleared after reset
- Test navigation to onboarding after reset

---

## Design System

### Theme Configuration
```python
theme = ft.Theme(
    color_scheme_seed=ft.colors.BLUE_GREY,
    use_material3=True,
)

dark_theme = ft.Theme(
    color_scheme_seed=ft.colors.BLUE_GREY,
    use_material3=True,
    color_scheme=ft.ColorScheme(
        brightness=ft.Brightness.DARK,
    ),
)
```

### Typography
- **Headers**: 24-32pt, Bold
- **Body**: 16-18pt, Regular
- **Exercise names**: 20pt, Bold
- **Set numbers**: 48pt, Bold (during workout)

### Colors
- **Primary**: Blue-grey (professional, non-distracting)
- **Success**: Green (#4CAF50)
- **Warning**: Orange (#FF9800)
- **Error**: Red (#F44336)
- **Background**: Dark (#121212)
- **Surface**: Dark grey (#1E1E1E)

### Touch Targets
- **Minimum size**: 44x44pt (Apple HIG)
- **Preferred size**: 56x56pt for primary actions
- **Spacing**: 8-16pt between interactive elements

### Loading States
- Use Flet `ProgressRing` for indefinite loading
- Use `ProgressBar` for determinate progress
- Always show loading overlay with dimmed background for API calls

### Error Handling
- Use `SnackBar` for transient errors
- Use `AlertDialog` for critical errors requiring acknowledgment
- Always provide user-friendly error messages

---

## Development Checklist

### Phase 1: Foundation
- [ ] Create `config.py` with settings (API URL, window size, timeouts)
- [ ] Create `storage.py` with local persistence (user_id, cache, pending_logs)
- [ ] Create `api_client.py` with all API methods + offline handling
- [ ] Create `state.py` with app state management
- [ ] Create `main.py` with routing and startup logic
- [ ] Configure window to 390x844, non-resizable
- [ ] Test desktop mode launch with mobile dimensions
- [ ] Test startup logic (with/without existing user)
- [ ] Test offline mode (load cached data)

### Phase 2: Onboarding
- [ ] Create onboarding UI layout with large touch targets
- [ ] Implement form validation
- [ ] Connect to `/onboard` API
- [ ] Add loading states with spinner
- [ ] Display AI-generated training plan summary
- [ ] Save user_id to local storage
- [ ] Add error handling
- [ ] Test complete onboarding flow
- [ ] Test navigation to calendar

### Phase 3: Calendar
- [ ] Create calendar UI layout with infinite scroll
- [ ] Implement virtual scrolling (backward unlimited, forward +7)
- [ ] Auto-center on "Today" at startup
- [ ] Fetch session status for visible date range
- [ ] Display workout indicators (status icons, split names)
- [ ] Implement on-demand "Generate Workout" button
- [ ] Cache fetched sessions to local storage
- [ ] Add offline mode banner
- [ ] Add Settings icon → Settings view
- [ ] Test infinite scroll behavior
- [ ] Test offline mode (cached sessions display)
- [ ] Test navigation flows

### Phase 4: Workout
- [ ] Create workout UI layout with exercise cards
- [ ] Display exercise details (sets, reps, weight, notes)
- [ ] Display `previous_performance` from backend
- [ ] Implement set logging inputs (weight, reps, RPE slider)
- [ ] Connect to `/log_set` API with offline queueing
- [ ] Build rest timer (countdown, skip, +30s)
- [ ] Add progress tracking (sets completed / total)
- [ ] Display AI feedback in snackbar
- [ ] Auto-advance to next set after logging
- [ ] Test complete workout flow
- [ ] Test offline queueing (log sets without backend)
- [ ] Test state persistence (survive app crash)

### Phase 5: Summary
- [ ] Create summary UI layout
- [ ] Calculate workout statistics (volume, duration, avg RPE)
- [ ] Mark session as COMPLETED via API
- [ ] Display AI-generated summary (future)
- [ ] Test summary calculations
- [ ] Test navigation back to calendar

### Phase 6: Settings
- [ ] Create settings UI layout
- [ ] Display user profile (name, age, weight, equipment, goals)
- [ ] Add "Reset Profile" button with confirmation dialog
- [ ] Implement reset logic (clear backend + local storage)
- [ ] Test reset flow end-to-end
- [ ] Test navigation to onboarding after reset

### Phase 7: Polish
- [ ] Review all error states (friendly messages)
- [ ] Test offline sync (pending logs retry)
- [ ] Add loading skeletons for async operations
- [ ] Refine animations/transitions
- [ ] Test on mobile window (390x844)
- [ ] Performance optimization
- [ ] Add visual feedback for all touch interactions

### Phase 8: Mobile Deployment
- [ ] Test in Flet web mode
- [ ] Build IPA for iPhone
- [ ] Deploy to TestFlight
- [ ] Test on physical device
- [ ] Address mobile-specific issues (touch targets, performance)
- [ ] Final polish based on device testing

---

## API Endpoint Reference

### Health Check
```python
GET /health
Response: {
    "status": "healthy",
    "api_version": "1.0.0",
    "llm_provider": "msty",
    "llm_model": "llama3.2:3b-instruct-q8_0",
    "llm_connection": true,
    "database_connection": true
}
```

### Onboarding
```python
POST /onboard
Body: {
    "name": "John Doe",
    "age": 30,
    "weight_kg": 80.0,
    "equipment_list": ["dumbbells", "bench"],
    "goals": {"primary": "build muscle"},
    "injuries": []
}
Response: {
    "user_id": 1,
    "message": "Welcome to IronOS!",
    "initial_plan_summary": "AI-generated training philosophy..."
}
```

### Generate Workout
```python
POST /generate_session
Body: {
    "user_id": 1,
    "date": "2025-12-31"
}
Response: {
    "session_id": 1,
    "date": "2025-12-31",
    "workout_plan": {
        "split_name": "Push Day",
        "exercises": [
            {
                "name": "Dumbbell Bench Press",
                "sets": 3,
                "reps": 10,
                "weight_kg": 25.0,
                "notes": "Increase by 2.5kg from last week"
            }
        ],
        "total_estimated_time_minutes": 45,
        "ai_context": "Focus on progressive overload"
    }
}
```

### Log Set
```python
POST /log_set
Body: {
    "session_id": 1,
    "exercise_name": "Dumbbell Bench Press",
    "set_number": 1,
    "weight_kg": 25.0,
    "reps": 10,
    "rpe": 7
}
Response: {
    "log_id": 1,
    "message": "Set logged successfully!",
    "recommended_rest_seconds": 90,
    "ai_feedback": "Great work! RPE is optimal."
}
```

### Get Session
```python
POST /get_session
Body: {
    "user_id": 1,
    "date": "2025-12-31"
}
Response: {
    "session": {
        "session_id": 1,
        "date": "2025-12-31",
        "status": "in_progress",
        "split_name": "Push Day",
        "completion_percentage": 33
    },
    "workout_plan": { /* WorkoutPlan object */ },
    "logged_sets": [
        {
            "exercise_name": "Dumbbell Bench Press",
            "set_number": 1,
            "weight_kg": 25.0,
            "reps": 10,
            "rpe": 7,
            "ai_notes": "Great work!"
        }
    ]
}
```

---

## Backend Changes Required

Before starting frontend development, these backend modifications are needed:

### 1. New Endpoint: Check User Exists
```python
@app.get("/user/{user_id}")
async def get_user(user_id: int):
    """Check if user exists"""
    # Returns 200 with user data or 404 if not found
```

### 2. New Endpoint: Delete User (for Reset Profile)
```python
@app.delete("/user/{user_id}")
async def delete_user(user_id: int):
    """Delete user and all associated data"""
    # Deletes user, all sessions, all exercise logs
```

### 3. Exercise Schema Enhancement
Add `previous_performance` field to Exercise schema:
```python
class Exercise(BaseModel):
    name: str
    sets: int
    reps: int
    weight_kg: Optional[float]
    notes: Optional[str]
    previous_performance: Optional[str] = None  # NEW: e.g., "Last: 95kg × 5 @ RPE 8"
```

### 4. Workout Generator Enhancement
Modify `workout_generator.py` to:
- Query last session with same exercise
- Calculate `previous_performance` string
- Inject into each exercise in generated workout

---

## Software Requirements

### For Development (macOS)
- **Python 3.12+** ✅ (already installed)
- **Flet** ✅ (in requirements.txt)
- **No additional software needed** - Flet runs natively on macOS

### VSCode Extensions (Optional but Recommended)
- **Python** (ms-python.python) - For code completion and debugging
- **Pylance** (ms-python.vscode-pylance) - Advanced Python IntelliSense
- **Flet** (flet.flet-vscode) - If available, for Flet-specific features

### Testing
- Desktop mode: `python app_frontend/main.py` (no additional setup)
- Web mode: `flet run --web app_frontend/main.py` (uses built-in Flet server)
- iPhone deployment: Requires Apple Developer account + Xcode (Phase 8)

---

## Next Steps

### Immediate Actions
1. ✅ **Review this plan** - Architecture decisions confirmed
2. 🔄 **Backend changes** - Add GET/DELETE /user endpoints + previous_performance
3. 🚀 **Start Phase 1** - Build foundation (API client, config, state, routing, storage)

### Development Flow
1. **Phase 1**: Foundation (~1-2 days)
   - Build core infrastructure
   - Test desktop mode launch with mobile dimensions
   - Verify offline mode works
2. **Phase 2-6**: Feature development (~3-5 days)
   - Build views iteratively
   - Test each phase thoroughly in desktop mode
3. **Phase 7**: Polish (~1-2 days)
   - Refine UX, error handling, performance
4. **Phase 8**: Mobile deployment (~1 day)
   - Build IPA and test on iPhone
   - Final adjustments for real device
