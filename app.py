"""Dekhbal.ai — Root Application Entrypoint

Direct entrypoint for uvicorn and standalone execution:
    uvicorn app:app --reload
    python app.py
"""

import sys
from pathlib import Path

# Ensure project root is in python search path
root_dir = Path(__file__).resolve().parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

# Expose ASGI application
from campusshield.api.app import app

if __name__ == "__main__":
    import uvicorn
    from campusshield.config.settings import settings
    uvicorn.run(
        "app:app",
        host=settings.api.host,
        port=settings.api.port,
        reload=settings.api.reload or True,
    )
