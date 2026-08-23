"""Application-wide exception types.

Every exception carries an `error_code` and a `message` that is safe to show
a user directly — no stack traces, no internal terms. API handlers translate
these into `{"detail": message, "error_code": error_code}` responses.
"""


class EvalonError(Exception):
    """Base class for every application exception."""

    default_message = "Something went wrong. Please try again."
    error_code = "evalon_error"
    status_code = 500

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class InvalidCredentialsError(EvalonError):
    """Raised when login email/password don't match, or a token is missing/invalid/expired."""

    default_message = "Incorrect email or password."
    error_code = "invalid_credentials"
    status_code = 401


class InactiveUserError(EvalonError):
    """Raised when an authenticated user's account has been deactivated."""

    default_message = "This account has been deactivated."
    error_code = "inactive_user"
    status_code = 401


class EmailAlreadyExistsError(EvalonError):
    """Raised on registration when the email is already in use."""

    default_message = "An account with this email already exists."
    error_code = "email_already_exists"
    status_code = 409


class PermissionDeniedError(EvalonError):
    """Raised when an authenticated user lacks the role or ownership required for an action."""

    default_message = "You don't have permission to do that."
    error_code = "permission_denied"
    status_code = 403


class NotFoundError(EvalonError):
    """Raised when a requested resource doesn't exist."""

    default_message = "The requested resource was not found."
    error_code = "not_found"
    status_code = 404


class InvalidStatusTransitionError(EvalonError):
    """Raised when a hackathon status change skips or reverses a stage."""

    default_message = "That status transition isn't allowed."
    error_code = "invalid_status_transition"
    status_code = 400


class InvalidCriteriaWeightsError(EvalonError):
    """Raised when a hackathon's criteria weights don't sum to 1.0."""

    default_message = "Criteria weights must sum to 1.0."
    error_code = "invalid_criteria_weights"
    status_code = 400


class AlreadyJoinedError(EvalonError):
    """Raised when a participant tries to join a hackathon they're already part of."""

    default_message = "You've already joined this hackathon."
    error_code = "already_joined"
    status_code = 409


class ModelUnavailableError(EvalonError):
    """Raised when the model lock could not be acquired within its timeout."""

    default_message = "The evaluation model is currently busy. Please try again shortly."
    error_code = "model_unavailable"


class RepositoryTooLargeError(EvalonError):
    """Raised when a submitted repository exceeds the ingestion caps."""

    default_message = "This repository exceeds the size limit for evaluation."
    error_code = "repository_too_large"


class CloneFailedError(EvalonError):
    """Raised when a repository could not be cloned."""

    default_message = "Evalon could not clone this repository. Check that the URL is public and correct."
    error_code = "clone_failed"


class EvaluationFailedError(EvalonError):
    """Raised when the evaluation pipeline fails in a way with no safe fallback."""

    default_message = "Evaluation failed unexpectedly. The team has been notified."
    error_code = "evaluation_failed"


class InvalidRepositoryUrlError(EvalonError):
    """Raised when a submitted URL isn't shaped like a GitHub repository URL."""

    default_message = "That doesn't look like a valid GitHub repository URL."
    error_code = "invalid_repository_url"
    status_code = 400


class RepositoryNotAccessibleError(EvalonError):
    """Raised when the GitHub existence check finds the repo missing or private."""

    default_message = "That repository is private or doesn't exist."
    error_code = "repository_not_accessible"
    status_code = 400


class HackathonNotActiveError(EvalonError):
    """Raised when a submission is attempted against a non-active hackathon."""

    default_message = "This hackathon isn't accepting submissions right now."
    error_code = "hackathon_not_active"
    status_code = 400


class NotJoinedError(EvalonError):
    """Raised when a user tries to submit without having joined the hackathon."""

    default_message = "Join this hackathon before submitting."
    error_code = "not_joined"
    status_code = 403


class AlreadySubmittedError(EvalonError):
    """Raised when a user already has a non-failed submission for this hackathon."""

    default_message = "You've already submitted to this hackathon."
    error_code = "already_submitted"
    status_code = 409


class SubmissionNotDeletableError(EvalonError):
    """Raised when deletion is attempted on a submission that has reached evaluation."""

    default_message = "This submission can no longer be deleted."
    error_code = "submission_not_deletable"
    status_code = 400


class HackathonNotReadyToFinalizeError(EvalonError):
    """Raised when finalize is attempted before every submission has settled, or a second time."""

    default_message = "This hackathon cannot be finalized right now."
    error_code = "hackathon_not_ready_to_finalize"
    status_code = 400


class RankingsAlreadyFinalizedError(EvalonError):
    """Raised when a reorder is attempted after the hackathon's rankings are already finalized."""

    default_message = "Rankings are already finalized and can no longer be reordered."
    error_code = "rankings_already_finalized"
    status_code = 400


class InvalidRankingReorderError(EvalonError):
    """Raised when a reorder request doesn't name every currently ranked submission exactly once."""

    default_message = "The reorder must include every currently ranked submission exactly once."
    error_code = "invalid_ranking_reorder"
    status_code = 400
