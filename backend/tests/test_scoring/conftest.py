"""Re-exports Phase 8's hackathon/submission fixtures and repo-context factories
for Phase 9's scoring tests, rather than duplicating them.
"""

from tests.test_agents.conftest import (  # noqa: F401
    hackathon,
    make_repo_context,
    make_static_analysis_report,
    submission,
)
