"""Re-encrypt stored tenant API keys and tool signing secrets with the active master key.

Rotation steps:
  1. Generate a new key and put it FIRST in ENCRYPTION_KEYS, keeping the old one after it:
       ENCRYPTION_KEYS=v2:<new>,v1:<old>
  2. Deploy, then run:  python -m app.scripts.rotate_encryption_key
  3. Once it reports 0 remaining, remove v1 from ENCRYPTION_KEYS.
"""

import asyncio

from app.core.logging import setup_logging
from app.db.session import SessionLocal, engine
from app.services import provider_keys, tools


async def main() -> None:
    async with SessionLocal() as db:
        keys = await provider_keys.reencrypt_all(db)
        secrets = await tools.reencrypt_all(db)
    await engine.dispose()
    print(f"Re-encrypted {keys} key(s) and {secrets} tool secret(s) with the active master key.")


if __name__ == "__main__":
    setup_logging()
    asyncio.run(main())
