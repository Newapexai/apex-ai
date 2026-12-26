from typing import Annotated

from fastapi import Depends, HTTPException, Request

from ..container import Services


def get_services(request: Request) -> Services:
    return request.app.state.services


def local_only(request: Request) -> None:
    """Some actions belong to the person at the PC, not to a paired phone."""
    if not request.state.local:
        raise HTTPException(403, "Only available on the PC itself")


S = Annotated[Services, Depends(get_services)]
