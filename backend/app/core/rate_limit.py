"""The shared slowapi `Limiter` instance. `/auth/*` is rate-limited to 10/min per IP."""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
