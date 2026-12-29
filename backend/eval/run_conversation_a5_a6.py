"""Run A.5 and A.6 grounding and batch cases against disposable ledgers."""

import asyncio
from pathlib import Path

from run_conversation_v2 import main

if __name__ == "__main__":
    asyncio.run(main(Path(__file__).parent / "conversation-a5-a6.json", "A.5/A.6 "))
