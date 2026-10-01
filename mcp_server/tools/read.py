from typing import Annotated, Optional

import httpx

from app.config.settings import settings
from app.context import jwt_token
from mcp_server.app import mcp


async def _get(path: str, params: dict | None = None) -> dict:
    token = jwt_token.get()
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{settings.DEVBOARD_ISSUE_TRACKER_URL}{path}",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
        )
        resp.raise_for_status()
        return resp.json()


# --- Sprints ---


@mcp.tool()
async def get_project_sprints(
    project_id: Annotated[str, "UUID of the project"],
    status: Annotated[
        Optional[str],
        "Filter by sprint status: planned | active | completed. Omit to get all sprints.",
    ] = None,
) -> dict:
    """List all sprints for a project, including their IDs, names, goals, dates, and 
    status.

    Use this tool whenever you need sprint UUIDs — for example, before calling
    get_burndown_report, which requires a sprint_id. To get the active sprint,
    pass status='active'. Returns a paginated list with fields: id, name, goal,
    start_date, end_date, status."""
    params = {}
    if status:
        params["status"] = status
    return await _get(f"/api/projects/{project_id}/sprints/", params or None)


# --- Reports ---


@mcp.tool()
async def get_burndown_report(
    project_id: Annotated[str, "UUID of the project"],
    sprint_id: Annotated[
        str, "UUID of the sprint. Call get_project_sprints first to obtain this value."
    ],
) -> dict:
    """Get the burndown chart data for a specific sprint.

    Shows how story points were completed over the sprint duration compared to
    the ideal burn rate. Returns: sprint metadata (name, status, total_points,
    start_date, end_date) and a daily data array with fields: date,
    remaining_points, ideal_points. Use this to answer questions about sprint
    progress, whether the team is on track, and how work was distributed over time.
    Requires a sprint_id — call get_project_sprints first if you don't have one."""
    return await _get(
        f"/api/projects/{project_id}/reports/burndown/",
        {"sprint_id": sprint_id},
    )


@mcp.tool()
async def get_velocity_report(
    project_id: Annotated[str, "UUID of the project"],
    limit: Annotated[
        int,
        "Number of most recent sprints to include, between 1 and 50. Defaults to 10.",
    ] = 10,
) -> dict:
    """Get the sprint velocity report for a project.

    Velocity measures how many story points the team completed per sprint.
    Returns a paginated list of sprints with fields: sprint_id, sprint_name,
    completed_points. Use this to answer questions about team throughput,
    capacity trends, and whether velocity is improving or declining over time."""
    return await _get(
        f"/api/projects/{project_id}/reports/velocity/",
        {"limit": limit},
    )


@mcp.tool()
async def get_project_summary(
    project_id: Annotated[str, "UUID of the project"],
) -> dict:
    """Get a 7-day daily snapshot summary of the project.

    Returns one entry per day for the last 7 days. Each entry contains:
    todo_count, in_progress_count, done_count, points_completed, snapshot_date.
    Use this to answer questions about recent project health, current workload
    distribution across statuses, and how many points were completed this week."""
    return await _get(f"/api/projects/{project_id}/reports/summary/")


@mcp.tool()
async def get_activity_report(
    project_id: Annotated[str, "UUID of the project"],
    since: Annotated[
        Optional[str],
        "Start date in ISO 8601 format, e.g. 2025-01-01. Defaults to 30 days ago if omitted.",
    ] = None,
    until: Annotated[
        Optional[str],
        "End date in ISO 8601 format, e.g. 2025-01-31. Defaults to today if omitted.",
    ] = None,
    user_id: Annotated[
        Optional[str],
        "UUID of a specific user to filter results to. Omit to get all members.",
    ] = None,
) -> dict:
    """Get the user activity report for a project over a date range.

    Shows per-user contributions: tickets_created, tickets_completed,
    comments_added, and a daily_breakdown array for each user. Use this to
    answer questions about individual or team productivity, who is most active,
    contribution comparisons, and workload trends over time. If no date range
    is provided the API defaults to the last 30 days."""
    params: dict = {}
    if since:
        params["since"] = since
    if until:
        params["until"] = until
    if user_id:
        params["user_id"] = user_id
    return await _get(f"/api/projects/{project_id}/reports/activity/", params or None)


# --- Labels ---


@mcp.tool()
async def get_project_labels(
    project_id: Annotated[str, "UUID of the project"],
) -> dict:
    """List all labels defined in the project.

    Returns a paginated list with fields: id, name, color. Call this before
    creating a ticket with labels so you can resolve label names to their UUIDs.
    Also useful for answering questions about how the project categorises work."""
    return await _get(f"/api/projects/{project_id}/labels/")


# --- Tickets ---


@mcp.tool()
async def get_project_tickets(
    project_id: Annotated[str, "UUID of the project"],
    status: Annotated[
        Optional[str], "Filter by ticket status, e.g. todo | in_progress | done."
    ] = None,
    ticket_type: Annotated[
        Optional[str], "Filter by ticket type: story | task | bug | epic | subtask."
    ] = None,
    priority: Annotated[
        Optional[str], "Filter by priority: low | medium | high | critical."
    ] = None,
    sprint_id: Annotated[
        Optional[str],
        "UUID of a sprint to filter tickets to. Call get_project_sprints first if needed.",
    ] = None,
    assignee_id: Annotated[
        Optional[str], "UUID of a user to filter tickets assigned to them."
    ] = None,
    limit: Annotated[int, "Page size, defaults to 20."] = 20,
    offset: Annotated[int, "Page offset for pagination, defaults to 0."] = 0,
) -> dict:
    """List tickets in a project with optional filters.

    Each ticket includes: id, number, type, title, description, status, priority,
    story_points, sprint, labels, assignee, parent_id. Combine filters to answer
    specific questions, e.g. all open bugs in the current sprint, or all high-priority
    tasks assigned to a particular user."""
    params: dict = {"limit": limit, "offset": offset}
    if status:
        params["status"] = status
    if ticket_type:
        params["type"] = ticket_type
    if priority:
        params["priority"] = priority
    if sprint_id:
        params["sprint_id"] = sprint_id
    if assignee_id:
        params["assignee_id"] = assignee_id
    return await _get(f"/api/projects/{project_id}/tickets/", params)


@mcp.tool()
async def get_project_board(
    project_id: Annotated[str, "UUID of the project"],
) -> dict:
    """List all tickets in the currently active sprint (board view).

    Returns the same ticket fields as get_project_tickets. Use this when the
    user asks about the current sprint's work, what is in progress, or the
    state of the board right now."""
    return await _get(f"/api/projects/{project_id}/board/")


# --- Activity feed ---


@mcp.tool()
async def get_project_activity(
    project_id: Annotated[str, "UUID of the project"],
    limit: Annotated[
        int, "Number of events to return, between 20 and 100. Defaults to 20."
    ] = 20,
) -> dict:
    """Get the project activity feed: a chronological log of recent events.

    Each event includes: event_type, actor_id, title, body, ticket_ids,
    ticket_keys, occurred_at. Events cover ticket creation, status changes,
    assignments, comments, and sprint actions. Use this for a narrative view
    of what has been happening in the project recently."""
    return await _get(f"/api/projects/{project_id}/analytics/", {"limit": limit})


# --- Members ---


@mcp.tool()
async def get_project_members(
    project_id: Annotated[str, "UUID of the project"],
) -> dict:
    """Get all members of a project as a mapping of user ID to full name.

    Returns a dict like {"<uuid>": "Jane Smith", ...}. Use this to resolve
    user UUIDs to human-readable names when presenting activity reports,
    ticket assignees, or contribution data to the user."""
    data = await _get(f"/api/projects/{project_id}/members/")
    return {
        m["user"]["id"]: f"{m['user']['first_name']} {m['user']['last_name']}"
        for m in data.get("items", [])
    }
