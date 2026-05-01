"""
Frontend Configuration

Global constants for API communication, window dimensions, and timeouts.
"""

# API Configuration
API_BASE_URL = "http://localhost:8000"

# Window Configuration (Mobile-strict: iPhone dimensions)
WINDOW_WIDTH = 390
WINDOW_HEIGHT = 844
WINDOW_RESIZABLE = False

# Timeout Configuration
TIMEOUT_NORMAL = 30.0  # For normal API calls (health, get user, etc.)
TIMEOUT_LLM = 120.0    # For LLM-dependent calls (workout generation, feedback)

# UI Configuration
THEME_MODE = "dark"
USE_MATERIAL_3 = True
PRIMARY_COLOR = "blue_grey"

# Offline Sync Configuration
SYNC_RETRY_INTERVAL_SECONDS = 30
MAX_PENDING_LOGS = 1000  # Safety limit to prevent unbounded growth
