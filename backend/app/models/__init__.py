"""All SQLAlchemy models, imported here so `Base.metadata` is fully populated for Alembic."""

from app.models.agent_result import AgentResult
from app.models.chat_message import ChatMessage
from app.models.chat_session import ChatSession
from app.models.criterion import Criterion
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.hackathon_participant import HackathonParticipant
from app.models.hackathon_stats import HackathonStats
from app.models.ranking import Ranking
from app.models.repo_embedding import RepoEmbedding
from app.models.submission import Submission
from app.models.user import User

__all__ = [
    "AgentResult",
    "ChatMessage",
    "ChatSession",
    "Criterion",
    "Evaluation",
    "Hackathon",
    "HackathonParticipant",
    "HackathonStats",
    "Ranking",
    "RepoEmbedding",
    "Submission",
    "User",
]
