"""Application-wide exception types.

Every exception carries an `error_code` and a `message` that is safe to show
a user directly — no stack traces, no internal terms. API handlers translate
these into `{"detail": message, "error_code": error_code}` responses.
"""


class EvalonError(Exception):
    """Base class for every application exception."""

    default_message = "Something went wrong. Please try again."
    error_code = "evalon_error"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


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
