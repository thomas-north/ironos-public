#!/usr/bin/env python3
"""
Startup script for IronOS Backend API

Run this first to start the FastAPI server.
"""

import uvicorn
from backend.llm_client import load_config

if __name__ == "__main__":
    config = load_config()
    host = config.get('app', {}).get('backend_host', '0.0.0.0')
    port = config.get('app', {}).get('backend_port', 8000)

    print("=" * 60)
    print("🏋️  IronOS Backend API")
    print("=" * 60)
    print(f"Starting server on {host}:{port}")
    print(f"LLM Provider: {config['llm']['provider']}")
    print()
    print("Press CTRL+C to stop")
    print("=" * 60)

    uvicorn.run(
        "backend.main:app",
        host=host,
        port=port,
        reload=True
    )
