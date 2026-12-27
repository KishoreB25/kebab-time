"""Windows-safe local dev launcher ensuring SelectorEventLoop for psycopg 3 async."""

import asyncio
import os
import sys

import uvicorn

if __name__ == "__main__":
    if sys.platform == "win32":
        # WHY: psycopg 3 async fails under Windows ProactorEventLoop, which uvicorn CLI enables by default.
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "127.0.0.1")
    config = uvicorn.Config("app.main:app", host=host, port=port, loop="none", reload=False)
    server = uvicorn.Server(config)
    asyncio.run(server.serve())
