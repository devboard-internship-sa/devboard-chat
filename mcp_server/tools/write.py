from typing import Annotated, Optional

import httpx

from app.config.settings import settings
from app.context import jwt_token
from mcp_server.app import mcp


async def _post(path: str, data: dict) -> dict:
    token = jwt_token.get()
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{settings.DEVBOARD_ISSUE_TRACKER_URL}{path}",
            json=data,
            headers={"Authorization": f"Bearer {token}"},
        )
        resp.raise_for_status()
        return resp.json()


async def _put(path: str, data: dict) -> dict:
    token = jwt_token.get()
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.put(
            f"{settings.DEVBOARD_ISSUE_TRACKER_URL}{path}",
            json=data,
            headers={"Authorization": f"Bearer {token}"},
        )
        resp.raise_for_status()
        return resp.json()


# --- Tickets ---


@mcp.tool()
async def create_ticket(
    project_id: Annotated[str, "UUID of the project"],
    title: Annotated[str, "Short descriptive title for the ticket"],
    ticket_type: Annotated[str, "Type of ticket: epic | story | task | bug | subtask"],
    description: Annotated[Optional[str], "Detailed description of the ticket"] = None,
    status: Annotated[
        Optional[str],
        "Initial status: to_do | in_progress | done. Defaults to to_do if omitted.",
    ] = None,
    priority: Annotated[Optional[str], "Priority: low | medium | high | urgent"] = None,
    story_points: Annotated[
        Optional[int],
        "Fibonacci estimate: 1 | 2 | 3 | 5 | 8 | 13 | 21. Not allowed on subtasks.",
    ] = None,
    sprint_id: Annotated[
        Optional[str],
        "UUID of the sprint to assign the ticket to. Call get_project_sprints first if needed.",
    ] = None,
    assignee_id: Annotated[
        Optional[str],
        "UUID of the user to assign. Call get_project_members first if needed.",
    ] = None,
    label_ids: Annotated[
        Optional[list[str]],
        "List of label UUIDs to attach. Call get_project_labels first if needed.",
    ] = None,
    parent_id: Annotated[
        Optional[str],
        "UUID of the parent ticket. Required for subtasks; optional for stories under an epic.",
    ] = None,
) -> dict:
    """Create a new ticket in a project.

    Before calling this tool:
    - Call get_project_labels to resolve label names to UUIDs if the user mentioned labels.
    - Call get_project_members to resolve an assignee name to their UUID if mentioned.
    - Call get_project_sprints to resolve a sprint name to its UUID if mentioned.

    Returns the created ticket with id, number, type, title, status, priority,
    story_points, labels, and assignee."""
    data: dict = {
        "title": title,
        "type": ticket_type,
    }
    if description is not None:
        data["description"] = description
    if status is not None:
        data["status"] = status
    if priority is not None:
        data["priority"] = priority
    if story_points is not None:
        data["story_points"] = story_points
    if sprint_id is not None:
        data["sprint_id"] = sprint_id
    if assignee_id is not None:
        data["assignee_id"] = assignee_id
    if label_ids is not None:
        data["label_ids"] = label_ids
    if parent_id is not None:
        data["parent_id"] = parent_id

    return await _post(f"/api/projects/{project_id}/tickets/", data)


@mcp.tool()
async def update_ticket(
    ticket_id: Annotated[str, "UUID of the ticket to update"],
    title: Annotated[Optional[str], "New title for the ticket"] = None,
    ticket_type: Annotated[
        Optional[str], "New type: epic | story | task | bug | subtask"
    ] = None,
    description: Annotated[Optional[str], "New description"] = None,
    status: Annotated[Optional[str], "New status: to_do | in_progress | done"] = None,
    priority: Annotated[
        Optional[str], "New priority: low | medium | high | urgent"
    ] = None,
    story_points: Annotated[
        Optional[int],
        "New estimate: 1 | 2 | 3 | 5 | 8 | 13 | 21. Not allowed on subtasks. Pass null to clear.",
    ] = None,
    sprint_id: Annotated[
        Optional[str],
        "UUID of the sprint to move the ticket to. Call get_project_sprints if needed. Pass null to remove from sprint.",
    ] = None,
    assignee_id: Annotated[
        Optional[str],
        "UUID of the new assignee. Call get_project_members if needed. Pass null to unassign.",
    ] = None,
    label_ids: Annotated[
        Optional[list[str]],
        "Full list of label UUIDs to set. Replaces existing labels. Call get_project_labels if needed.",
    ] = None,
    parent_id: Annotated[
        Optional[str], "UUID of the parent ticket. Pass null to detach."
    ] = None,
) -> dict:
    """Update an existing ticket. Only the fields you provide will be changed.

    Before calling this tool:
    - Call get_project_members to resolve an assignee name to UUID if mentioned.
    - Call get_project_sprints to resolve a sprint name to UUID if mentioned.
    - Call get_project_labels to resolve label names to UUIDs if mentioned.
    - Note: label_ids replaces all existing labels on the ticket, not appends.

    Returns the updated ticket."""
    data: dict = {}
    if title is not None:
        data["title"] = title
    if ticket_type is not None:
        data["type"] = ticket_type
    if description is not None:
        data["description"] = description
    if status is not None:
        data["status"] = status
    if priority is not None:
        data["priority"] = priority
    if story_points is not None:
        data["story_points"] = story_points
    if sprint_id is not None:
        data["sprint_id"] = sprint_id
    if assignee_id is not None:
        data["assignee_id"] = assignee_id
    if label_ids is not None:
        data["label_ids"] = label_ids
    if parent_id is not None:
        data["parent_id"] = parent_id

    return await _put(f"/api/tickets/{ticket_id}/", data)


# --- Labels ---


@mcp.tool()
async def create_label(
    project_id: Annotated[str, "UUID of the project"],
    name: Annotated[str, "Display name for the label"],
    color: Annotated[
        Optional[str],
        "Hex color code e.g. #FF5733. Max 9 characters. Defaults to #6B7280 if omitted.",
    ] = None,
) -> dict:
    """Create a new label in a project.

    Returns the created label with id, name, color, and project.
    After creating, the label UUID can be used in create_ticket via label_ids."""
    data: dict = {"name": name}
    if color is not None:
        data["color"] = color
    return await _post(f"/api/projects/{project_id}/labels/", data)
