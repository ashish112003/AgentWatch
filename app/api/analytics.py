"""
app/api/analytics.py
─────────────────────
FastAPI router for analytics and observability endpoints.

Endpoints:
  GET /analytics/stats                 — platform-wide aggregates (dashboard header)
  GET /analytics/stats/{agent_id}      — per-agent aggregate breakdown
  GET /analytics/tool-latency          — avg + P95 latency per tool

These endpoints feed the Bootstrap dashboard's summary cards and charts.
They are all read-only and require JWT authentication.

Response caching note:
  These aggregate queries are potentially expensive on large datasets.
  For production, consider:
    • A 30-second in-memory cache (functools.lru_cache on the service layer).
    • A Redis cache keyed by endpoint + invalidated on new run_end events.
    • Materialised views in PostgreSQL updated by a background task.
  For the SQLite MVP, direct queries on each request are fast enough
  with row counts in the thousands.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.auth.dependencies import get_current_agent
from app.models.agent import Agent
from app.schemas.audit import SystemStats, AgentStats, ToolLatencyStat
from app.services import audit_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/stats",
    response_model=SystemStats,
    status_code=status.HTTP_200_OK,
    summary="Platform-wide aggregate statistics",
    description=(
        "Returns counters for the entire AgentWatch platform: "
        "total agents, runs, events, tool calls, violations, and "
        "violation rate.  Also includes per-tool latency stats. "
        "Used by the dashboard summary cards."
    ),
    responses={
        200: {"description": "Platform statistics."},
        401: {"description": "Missing or invalid JWT."},
    },
)
async def get_system_stats(
    _auth: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
) -> SystemStats:
    """
    Retrieve platform-wide aggregate statistics.

    Executes three DB queries (agent count, run counts by status,
    event counts by type) plus the tool latency sub-queries.
    All results reflect the live state of the database at request time.

    Example:
        GET /analytics/stats
        Authorization: Bearer <token>
    """
    return await audit_service.get_system_stats(db)


@router.get(
    "/stats/{agent_id}",
    response_model=AgentStats,
    status_code=status.HTTP_200_OK,
    summary="Per-agent aggregate statistics",
    description=(
        "Returns run counts, event counts, violation rate, average run "
        "latency, and tools used for a specific agent. "
        "Used by the agent detail panel in the dashboard."
    ),
    responses={
        200: {"description": "Agent statistics."},
        401: {"description": "Missing or invalid JWT."},
        404: {"description": "Agent not found."},
    },
)
async def get_agent_stats(
    agent_id: str,
    _auth: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
) -> AgentStats:
    """
    Retrieve aggregate statistics for a single agent.

    Returns 404 if no agent with the given ID exists.

    Example:
        GET /analytics/stats/3fa85f64-5717-4562-b3fc-2c963f66afa6
        Authorization: Bearer <token>
    """
    try:
        return await audit_service.get_agent_stats(db, agent_id)
    except ValueError as exc:
        # audit_service raises ValueError when the agent is not found.
        # Convert to HTTP 404 here — the service layer stays HTTP-agnostic.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )


@router.get(
    "/tool-latency",
    response_model=list[ToolLatencyStat],
    status_code=status.HTTP_200_OK,
    summary="Tool latency statistics",
    description=(
        "Returns average and approximate P95 latency in milliseconds "
        "for each tool, sorted by call count descending. "
        "Only includes tools that have at least one recorded tool_end event. "
        "Used by the dashboard latency chart."
    ),
    responses={
        200: {"description": "List of tool latency statistics."},
        401: {"description": "Missing or invalid JWT."},
    },
)
async def get_tool_latency(
    _auth: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
) -> list[ToolLatencyStat]:
    """
    Retrieve latency statistics per tool.

    Returns an empty list if no tool_end events have been recorded yet
    (e.g. a fresh deployment with no runs completed).

    Example:
        GET /analytics/tool-latency
        Authorization: Bearer <token>
    """
    return await audit_service.get_tool_latency_stats(db)