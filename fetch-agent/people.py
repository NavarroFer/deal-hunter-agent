"""Cuenta cuántas personas distintas le escribieron al agente, sin guardar quiénes son.

En people.txt queda un código por persona: el HMAC de su dirección con AGENT_SEED.
No se guarda la dirección ni el mensaje.
"""

from __future__ import annotations

import hmac
import logging
import os
import threading
from pathlib import Path

LOGGER = logging.getLogger("shipmas.people")
_LOCK = threading.Lock()


def record_person(sender: str) -> None:
    """Anota al remitente si es nuevo. Nunca corta la respuesta del agente."""
    seed = os.getenv("AGENT_SEED", "").strip()
    sender = (sender or "").strip()
    if not seed or not sender:
        return
    path = Path(os.getenv("PEOPLE_FILE", "").strip() or Path(__file__).with_name("people.txt"))
    code = hmac.digest(seed.encode("utf-8"), sender.encode("utf-8"), "sha256").hex()[:24]
    try:
        with _LOCK:
            known = set(path.read_text(encoding="utf-8").split()) if path.exists() else set()
            if code in known:
                return
            with path.open("a", encoding="utf-8") as file:
                file.write(code + "\n")
        LOGGER.info("Personas distintas: %d", len(known) + 1)
    except (OSError, UnicodeError) as exc:
        LOGGER.warning("No pude anotar a la persona: %s", type(exc).__name__)
