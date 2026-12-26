import asyncio

from ..errors import AppError, Unavailable
from ..providers.hub import Hub


async def send_and_confirm(hub: Hub, tx: str, signature: str, last_valid_height: int, poll_s: float = 1.0) -> bool:
    """Sends a signed transaction until the blockchain confirms it or can no longer accept it."""
    errors = 0
    while errors < 20:
        try:
            status = await hub.rpc.status(signature)
            if status:
                if status.get("err"):
                    return False
                if status.get("confirmationStatus") in ("confirmed", "finalized"):
                    return True
            elif await hub.rpc.block_height() > last_valid_height + 5:
                last = await hub.rpc.status(signature)  # it may have landed between the two questions
                return last is not None and not last.get("err")
            else:
                await hub.rpc.send(tx)
            errors = 0
        except Unavailable:
            errors += 1
        except AppError:
            pass  # a node refused to forward it; the status decides
        await asyncio.sleep(poll_s)
    return False
