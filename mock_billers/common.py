"""Shared state and admin endpoints for the mock billers.

Every mock can be told to fail on purpose through POST /admin/behavior.
"""
import asyncio
from dataclasses import dataclass, field

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field


@dataclass
class MockState:
    mode: str = "ok"
    delay_seconds: float = 0.0
    callback_delay_seconds: float = 0.0
    payments: dict[str, dict] = field(default_factory=dict)
    counter: int = 0

    def reset(self) -> None:
        self.mode = "ok"
        self.delay_seconds = 0.0
        self.callback_delay_seconds = 0.0
        self.payments.clear()
        self.counter = 0

    def next_id(self, prefix: str) -> str:
        self.counter += 1
        return f"{prefix}-{self.counter:06d}"


class BehaviorIn(BaseModel):
    mode: str
    delay_seconds: float = Field(default=0.0, ge=0, le=60)
    callback_delay_seconds: float = Field(default=0.0, ge=0, le=3600)


def admin_router(state: MockState, allowed_modes: set[str]) -> APIRouter:
    router = APIRouter(prefix="/admin", tags=["mock-control"])

    @router.post("/behavior")
    def set_behavior(body: BehaviorIn):
        if body.mode not in allowed_modes:
            raise HTTPException(422, f"mode must be one of {sorted(allowed_modes)}")
        state.mode = body.mode
        state.delay_seconds = body.delay_seconds
        state.callback_delay_seconds = body.callback_delay_seconds
        return {"mode": state.mode, "delay_seconds": state.delay_seconds}

    @router.post("/reset")
    def reset():
        state.reset()
        return {"status": "reset"}

    @router.get("/payments")
    def received_payments():
        """What this biller actually received (used as the settlement file)."""
        return list(state.payments.values())

    return router


async def pause(seconds: float) -> None:
    if seconds > 0:
        await asyncio.sleep(seconds)
