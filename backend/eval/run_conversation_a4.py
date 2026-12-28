"""Run A.4 candidate-selection cases against disposable ledgers."""

import asyncio
from pathlib import Path

from run_conversation_v2 import main

if __name__ == "__main__":
    asyncio.run(main(Path(__file__).parent / "conversation-a4.json", "A.4 "))
