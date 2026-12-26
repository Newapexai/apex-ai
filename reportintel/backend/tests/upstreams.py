"""An imitation of the outside world for the browser test: Solana, Jupiter, DexScreener, GeckoTerminal, Stripe and Telegram on one port.

Only tests and screenshots use it. Everything it returns is invented, so it must never be used with a real deployment."""

import asyncio
import json
import sys
from base64 import b64decode, b64encode

import httpx
import uvicorn
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from world import World

world = World()
phantom = Keypair.from_seed(bytes(range(32)))                     # the customer's own wallet in the browser test
ids = iter(range(1, 10**9))


async def control(r: Request) -> JSONResponse:
    what, b = r.path_params["what"], json.loads(await r.body() or b"{}")
    if what == "token":
        return JSONResponse(world.token(b.pop("symbol"), **b))
    if what == "market":
        world.market[b.pop("mint")].update(b)
    elif what == "fund":
        world.chain.fund(b["address"], b["lamports"])
    elif what == "send":                                          # what Phantom does after the customer's confirmation
        tx = VersionedTransaction.from_bytes(b64decode(b["transaction"]))
        return JSONResponse(world.chain.send(b64encode(bytes(VersionedTransaction(tx.message, [phantom]))).decode()))
    elif what == "say":
        user = {"id": b["user"], "username": b.get("name", "customer").lower(), "first_name": b.get("name", "Customer")}
        chat = {"id": b["user"], "type": "private"}
        n = next(ids)
        world.updates.append({"update_id": n, **({"callback_query": {"id": str(n), "from": user, "data": b["press"], "message": {"message_id": n, "chat": chat}}} if "press" in b
                                                else {"message": {"message_id": n, "from": user, "chat": chat, "text": b["text"]}})})
    elif what == "messages":
        return JSONResponse([p for m, p in world.telegram if p.get("chat_id") == b["user"]])
    elif what == "pay":
        world.stripe[b["id"]]["payment_status"] = "paid"
    elif what == "state":
        return JSONResponse({"mints": {m["symbol"]: a for a, m in world.market.items()}, "phantom": str(phantom.pubkey()), "sessions": list(world.stripe), "sent": len(world.chain.sent)})
    return JSONResponse(True)


async def upstream(r: Request) -> Response:
    host, path = r.path_params["host"], r.path_params["path"]
    if path.endswith("getUpdates"):
        offset = json.loads(await r.body())["offset"]
        for _ in range(40):                                       # long polling, shorter than the real one
            if any(u["update_id"] >= offset for u in world.updates):
                break
            await asyncio.sleep(0.05)
    answer = world.handle(httpx.Request(r.method, f"https://{host}.test/{path}?{r.url.query}", content=await r.body()))
    return Response(answer.content, answer.status_code, media_type="application/json")


app = Starlette(routes=[Route("/control/{what}", control, methods=["POST"]), Route("/{host}/{path:path}", upstream, methods=["GET", "POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host=sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1", port=int(sys.argv[1]), log_level="warning")
