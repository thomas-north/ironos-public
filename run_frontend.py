#!/usr/bin/env python3
"""
Startup script for IronOS Mobile App

Run this after starting the backend.
"""

import os
import flet as ft
from app_frontend.main import main

if __name__ == "__main__":
    print("=" * 60)
    print("📱 IronOS Mobile App")
    print("=" * 60)
    print("Make sure the backend is running first!")
    print("Backend URL:", os.getenv("IRONOS_BACKEND_URL", "http://localhost:8000"))
    print()
    print("Press CTRL+C to stop")
    print("=" * 60)

    # Run as web app for testing (can also deploy to mobile)
    ft.app(target=main, view=ft.AppView.WEB_BROWSER)
