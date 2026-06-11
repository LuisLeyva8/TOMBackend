"""Rate limiting en memoria, equivalente al throttle de Laravel.

Suficiente para un despliegue single-process como el actual. Si se escala a
múltiples workers, sustituir por un backend compartido.
"""

import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request

from app.domain.exceptions import DomainError

_hits: dict[str, deque[float]] = defaultdict(deque)


def throttle(scope: str, max_attempts: int, per_seconds: int = 60) -> Callable[[Request], None]:
    def dependency(request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        key = f"{scope}:{ip}"
        now = time.monotonic()
        window = _hits[key]
        while window and now - window[0] > per_seconds:
            window.popleft()
        if len(window) >= max_attempts:
            raise DomainError("Demasiados intentos. Intenta más tarde.", status_code=429)
        window.append(now)

    return dependency
