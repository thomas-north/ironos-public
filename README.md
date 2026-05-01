# IronOS 🏋️

**Local-First AI Gym Tracker with Swappable LLM Providers**

IronOS is a privacy-focused workout tracking application that uses AI to generate personalized training programs and provide real-time feedback. All data stays on your device, and you control which AI model powers your workouts.

## Features

- **🧠 Swappable AI "Brain"**: Choose between local models (MSTY), OpenAI, or self-hosted options
- **📱 Mobile-First Design**: Flet-based UI designed for iPhone deployment
- **🔒 Privacy-First**: All data stored locally in SQLite, no cloud dependencies
- **📴 Offline-Ready**: Continue logging workouts even when disconnected
- **📈 Progressive Overload**: AI analyzes your workout history to recommend optimal weight/rep progression
- **⏱️ Smart Rest Timers**: Auto-calculated rest periods based on RPE (Rate of Perceived Exertion)
- **🎯 Personalized Workouts**: AI generates workouts based on your equipment, goals, and injury limitations

## Architecture

- **Backend**: FastAPI + SQLModel + SQLite
- **Frontend**: Flet (Python mobile framework)
- **AI Layer**: Pluggable LLM providers (currently supports MSTY/Llama 3.2)
- **Data**: Local SQLite database, no external dependencies

## Quick Start

### Prerequisites

- Python 3.12+
- [MSTY](https://msty.app) (for local AI) with Llama 3.2 3B model loaded
- Optional: Virtual environment (`.venv/` already configured)

### Installation

1. **Clone the repository**
```bash
git clone <repository-url>
cd ironOS
```

2. **Install dependencies**
```bash
# Activate virtual environment (optional)
source .venv/bin/activate  # macOS/Linux
# or
.venv\Scripts\activate  # Windows

# Install requirements
pip install -r requirements.txt
```

3. **Configure LLM provider**

Edit `config.yaml` to set your preferred AI provider:
```yaml
llm:
  provider: "msty"  # Options: "msty", "openai", "runpod"
```

For MSTY (default):
- Ensure MSTY is running on `http://localhost:1234`
- Load the Llama 3.2 3B model (or update `config.yaml` with your model name)

For OpenAI (future):
- Set `OPENAI_API_KEY` environment variable
- Change `provider: "openai"` in config.yaml

### Running the Application

1. **Start the backend** (required first):
```bash
python run_backend.py
```

The API will start on `http://localhost:8000` with hot-reload enabled.

2. **Start the frontend** (in a new terminal):
```bash
python run_frontend.py
```

The app will launch in desktop mode (390x844 - iPhone dimensions).

3. **Test the API** (optional):
```bash
python test_api.py
```

This will verify the backend, LLM connection, and core endpoints.

## Usage

### First Launch (Onboarding)

1. Enter your name, age, and weight (optional)
2. Select your available equipment (dumbbells, bench, pull-up bar, etc.)
3. Describe your fitness goals
4. List any injuries or limitations
5. The AI generates your personalized training philosophy

### Generating Workouts

1. Navigate the calendar to select a date
2. Tap "Generate Workout" for on-demand AI workout creation
3. The AI considers:
   - Your equipment and goals
   - Recent workout history (last 10 sessions)
   - Progressive overload principles
   - Your injury limitations

### Logging Workouts

1. Tap "Start Workout" on a planned session
2. For each set, enter:
   - Weight (kg)
   - Reps performed
   - RPE (1-10 scale)
3. Rest timer auto-starts based on RPE
4. AI provides real-time feedback on your performance

### Offline Mode

- The app works without backend connectivity
- Cached workouts load from local storage
- Set logs queue for sync when connection returns
- Offline indicator shows connection status

## Configuration

### `config.yaml` Structure

```yaml
llm:
  provider: "msty"  # Which AI provider to use

  msty:
    base_url: "http://localhost:1234/v1"
    model: "llama3.2:3b-instruct-q8_0"
    temperature: 0.7
    max_tokens: 2048

  # Future providers...
  openai:
    api_key: "${OPENAI_API_KEY}"
    model: "gpt-4-turbo-preview"

app:
  backend_host: "0.0.0.0"
  backend_port: 8000
  database_path: "ironos.db"
  default_rest_timer: 90  # seconds
  max_workout_history: 10  # sessions for AI context
```

### Environment Variables

Use `${VAR_NAME}` syntax in config.yaml to reference environment variables:

```bash
# .env file (create this)
OPENAI_API_KEY=your-openai-api-key
RUNPOD_BASE_URL=https://...
RUNPOD_API_KEY=your-runpod-api-key
```

## Development

### Project Structure

```
ironOS/
├── backend/                 # FastAPI backend
│   ├── main.py             # API endpoints
│   ├── database.py         # SQLModel models + CRUD
│   ├── llm_client.py       # LLM abstraction layer
│   └── services/           # Business logic
│       ├── onboarding.py   # User onboarding
│       └── workout_generator.py  # Workout generation
├── app_frontend/           # Flet mobile app
│   ├── main.py            # App entry point
│   ├── config.py          # Frontend config
│   ├── state.py           # App state management
│   ├── storage.py         # Local persistence
│   ├── api_client.py      # HTTP client
│   └── views/             # UI views
│       ├── onboarding.py
│       ├── calendar.py
│       └── workout.py
├── shared/                # Shared schemas
│   └── schemas.py         # Pydantic models (API contracts)
├── config.yaml            # App + LLM configuration
├── ironos.db             # SQLite database (auto-created)
├── run_backend.py        # Backend startup script
├── run_frontend.py       # Frontend startup script
└── test_api.py           # API test suite
```

### Development Workflow

1. **Backend development**: Edit files in `backend/`, server auto-reloads
2. **Frontend development**: Edit files in `app_frontend/`, restart frontend
3. **Schema changes**: Update `shared/schemas.py` (affects both frontend and backend)
4. **Database changes**: Edit `backend/database.py`, delete `ironos.db` to reset

### Testing

```bash
# Run API test suite
python test_api.py

# Manual testing checklist:
# 1. Start backend
# 2. Start MSTY with Llama 3.2 loaded
# 3. Run test_api.py
# 4. Start frontend
# 5. Test: onboarding → calendar → workout generation → logging
```

### Debugging

**Backend issues**:
- Check console output (full tracebacks enabled)
- Inspect database: `sqlite3 ironos.db`
- Test LLM: `curl http://localhost:1234/v1/models`

**Frontend issues**:
- Check console for startup sequence logs
- Inspect storage: Add debug prints in `storage.py`
- Test offline: Stop backend, launch frontend

**LLM issues**:
- Verify MSTY is running: Visit `http://localhost:1234`
- Check model loaded in MSTY UI
- Increase timeout in `llm_client.py` if needed (default: 120s)

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check + LLM status |
| `/user/{user_id}` | GET | Check if user exists |
| `/user/{user_id}` | DELETE | Delete user + all data |
| `/onboard` | POST | Create user + initial plan |
| `/generate_session` | POST | Generate workout for date |
| `/log_set` | POST | Log exercise set |
| `/get_session` | POST | Retrieve session details |
| `/complete_session` | POST | Mark workout complete |

Full API documentation: Start backend and visit `http://localhost:8000/docs`

## Roadmap

### Current Status (MVP)
- ✅ Single user mode (`user_id=1`)
- ✅ MSTY/Llama 3.2 integration
- ✅ Desktop development mode (390x844)
- ✅ Offline workout caching
- ✅ Basic calendar view
- ✅ Workout generation + logging

### Planned Features
- [ ] Complete all frontend views (calendar, workout, summary, settings)
- [ ] Rest timer implementation
- [ ] Progressive overload display (`previous_performance` field)
- [ ] OpenAI provider implementation
- [ ] RunPod provider implementation
- [ ] iPhone deployment (IPA build)
- [ ] Workout summary with AI analysis
- [ ] Multi-user support (authentication)

## Contributing

This is a personal project, but contributions are welcome! Key areas:

1. **LLM Providers**: Implement OpenAI or RunPod clients
2. **Frontend Views**: Complete remaining UI components
3. **AI Prompts**: Improve workout generation quality
4. **Testing**: Add unit tests for services

## Technical Details

### LLM Timeout Handling

All LLM calls use 120s timeout (local models are slower):
```python
# In llm_client.py
timeout=httpx.Timeout(connect=10.0, read=120.0, write=120.0, pool=10.0)
```

### JSON Extraction

Local models often add explanatory text around JSON. The extraction function handles:
1. Direct JSON parse
2. Extract between first `{` and last `}`
3. Extract from markdown code blocks

### Offline Sync Strategy

1. Frontend queues logs to `pending_logs` when offline
2. Background task retries every 30s
3. Successfully synced logs removed from queue
4. No user-facing errors during offline operation

## License

[Add your license here]

## Acknowledgments

- Built with [Flet](https://flet.dev) for cross-platform mobile UI
- Uses [FastAPI](https://fastapi.tiangolo.com) for backend API
- Local AI powered by [MSTY](https://msty.app) and Llama models
