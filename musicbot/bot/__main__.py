"""Start the Discord bot with python -m musicbot.bot."""
import asyncio
from .app import main

asyncio.run(main())
