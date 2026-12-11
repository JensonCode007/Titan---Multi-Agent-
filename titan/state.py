from dataclasses import dataclass, field
from uuid import UUID


@dataclass
class ConversationState:

    session_id: UUID

    turn_number: int = 0

    conversation_history: list = field(default_factory=list)

    # Project selection lasts for this run; records themselves are persistent.
    project_id: int | None = None
