"""
Deal Hunter Agent (Merry Shipmas, Fetch.ai uAgents / Agentverse).

Features:
- Immediate ChatAcknowledgement on every inbound ChatMessage
- Non-blocking Merry Shipmas telemetry via fetch_users_ping.track_shipmas_user(sender)
  (only on non-empty user text messages, never on empty session control frames)
- Hard 15-second SLA guard (asyncio.wait_for) with clean structured fallback
- run_specialist_task(): quote comparison and purchase orders (deal_hunter.py)
- Structured ASI:One response helper showing live model + latency proof
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import logging
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable, Sequence
from uuid import uuid4

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

import deal_hunter
import feedback
import quote_sources
from fetch_users_ping import track_shipmas_user
from llm_client import resolve_llm_config
from people import record_person

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s")
LOGGER = logging.getLogger("shipmas.fetch_agent")
_STATUS_RE = re.compile(r"[a-z][a-z0-9_]{0,40}")
_FAILURE_RE = re.compile(r"http:[1-5]\d{2}|[A-Za-z_][A-Za-z0-9_]{0,40}")

_PLACEHOLDER_SEEDS = {
    "",
    "replace-with-a-unique-random-seed-phrase",
    "replace-with-a-random-seed-phrase",
    "shipmas-dev-seed-change-me",
}

# Public Agentverse listing. The name is what ASI:One shows; the library
# derives the address from AGENT_SEED, so renaming does not move the agent.
DEFAULT_AGENT_NAME = "deal-hunter"
DEFAULT_AGENT_HANDLE = "deal-hunter"
AGENT_DESCRIPTION = (
    "Comparás de 2 a 5 presupuestos de proveedores. Los dejo en la misma moneda y con IVA, "
    "elijo uno y, cuando respondés confirmo, te dejo la orden de compra en PDF. "
    "Si el mail está autorizado, también la envío."
)
_README_PATH = Path(__file__).with_name("agentverse_readme.md")
_HANDLE_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$")
_PLACEHOLDER_HANDLES = {"", "your-agent-handle", "yourhandle"}
# Leftover names from the starter and the first listing. They yield the public name.
_PLACEHOLDER_NAMES = {"", "shipmas-specialist", "deal hunter"}


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        parsed = float(raw)
        return parsed if parsed > 0 else default
    except ValueError:
        return default


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        parsed = int(raw)
        return parsed if parsed > 0 else default
    except ValueError:
        return default


def is_placeholder_seed(seed: str) -> bool:
    cleaned = (seed or "").strip()
    return cleaned in _PLACEHOLDER_SEEDS or cleaned.startswith("replace-with-")


def public_profile() -> dict[str, str]:
    """Name, @handle, description and README published when the mailbox connects."""
    name = os.getenv("AGENT_NAME", "").strip()
    if name.lower() in _PLACEHOLDER_NAMES:
        name = DEFAULT_AGENT_NAME
    if len(name) > 32:
        raise ValueError("AGENT_NAME puede tener hasta 32 caracteres.")
    raw_handle = os.getenv("NEXT_PUBLIC_FETCH_HANDLE", "").strip().lstrip("@").lower()
    handle = DEFAULT_AGENT_HANDLE if raw_handle in _PLACEHOLDER_HANDLES else raw_handle
    if _HANDLE_RE.fullmatch(handle) is None:
        raise ValueError(
            "El @handle tiene que ser minúsculas, números y guiones, hasta 40 caracteres."
        )
    if len(AGENT_DESCRIPTION) > 300:
        raise ValueError("La descripción del perfil supera los 300 caracteres.")
    readme = _README_PATH.read_text(encoding="utf-8")
    if not readme.strip():
        raise ValueError("El README del perfil está vacío.")
    if len(readme) > 80_000:
        raise ValueError("El README del perfil supera los 80.000 caracteres.")
    return {
        "name": name,
        "handle": handle,
        "description": AGENT_DESCRIPTION,
        "readme_path": str(_README_PATH),
        "readme": readme,
    }


def mailbox_enabled() -> bool:
    return os.getenv("AGENT_MAILBOX", "true").lower() == "true"


def published_name() -> str:
    """Name ASI:One shows. A bad env value must not block the chat fallback."""
    try:
        return public_profile()["name"]
    except ValueError:
        return DEFAULT_AGENT_NAME


def present_chat_reply(reply: str) -> str:
    """Put the public name on the reply ASI:One renders. The web keeps its own title."""
    heading = f"### {published_name()}"
    text = (reply or "").strip()
    if text.startswith(deal_hunter.TITLE):
        text = text[len(deal_hunter.TITLE):].lstrip("\n")
    if text.startswith(heading):
        return text
    return f"{heading}\n\n{text}" if text else heading


def reset_state() -> None:
    deal_hunter.reset()


def log_request_outcome(result: object) -> None:
    """One log line per request: status, plus an HTTP code or exception type on failure.

    Addresses, keys, the sender and Resend's body never go in this line. A value
    that is not a status or a failure code is dropped instead of written out.
    """
    status = "unknown"
    failure = None
    if isinstance(result, dict):
        raw_status = result.get("status")
        if isinstance(raw_status, str) and _STATUS_RE.fullmatch(raw_status):
            status = raw_status
        raw_failure = result.get("failure")
        if isinstance(raw_failure, str) and _FAILURE_RE.fullmatch(raw_failure):
            failure = raw_failure
    if failure is None:
        LOGGER.info("Request finished status=%s", status)
    elif failure.startswith("http:"):
        LOGGER.info("Request finished status=%s http=%s", status, failure[5:])
    else:
        LOGGER.info("Request finished status=%s error=%s", status, failure)


def extract_user_text(content_items: Sequence[object]) -> str:
    """Extract non-empty text parts while ignoring session control frames."""
    text_parts: list[str] = []
    for item in content_items:
        item_type = getattr(item, "type", "")
        text = getattr(item, "text", None)
        if item_type == "text" and isinstance(text, str) and text.strip():
            text_parts.append(text.strip())
    return "\n".join(text_parts).strip()


def format_structured_reply(
    *,
    title: str,
    summary: str,
    actions: Sequence[str] = (),
    model: str = "unconfigured",
    latency_ms: int = 0,
    status: str = "completed",
) -> str:
    """Build a crisp structured reply readable in ASI:One chat cards."""
    lines = [
        f"### {title}",
        "",
        summary.strip(),
    ]
    if actions:
        lines.append("")
        lines.append("**Next actions:**")
        for idx, action in enumerate(actions, start=1):
            lines.append(f"{idx}. {action}")
    lines.append("")
    lines.append(f"`status: {status} | model: {model} | latency: {latency_ms} ms`")
    return "\n".join(lines)


async def run_specialist_task(
    user_text: str,
    *,
    sender: str,
    load_attachments: Callable[[], list] | None = None,
    sla_seconds: float = 15.0,
    chat_documents: bool = False,
) -> dict:
    """The agent's specialist work: Deal Hunter, plus the 'feedback:' fix list."""
    body = feedback.match_command(user_text)
    if body is not None:
        try:
            result = await asyncio.to_thread(
                feedback.analyze, body, timeout=_float_env("LLM_TIMEOUT_SECONDS", 12.0)
            )
        except ValueError as exc:
            return {"text": str(exc), "status": "needs_input"}
        return {"text": feedback.format_reply(result), "status": "feedback"}
    # Finish a bit before the SLA so the user gets a specific error, not the generic fallback.
    return await asyncio.to_thread(
        deal_hunter.run,
        user_text,
        sender=sender,
        load_attachments=load_attachments,
        budget_seconds=max(sla_seconds - 1.5, 1.0),
        chat_documents=chat_documents,
    )


def take_order_pdf(result: object, bucket: list[dict[str, bytes | str]] | None) -> None:
    """Copy a composed order PDF into the chat attachment list. The text reply stays plain."""
    if bucket is None or not isinstance(result, dict):
        return
    name = result.get("pdf_name")
    encoded = result.get("pdf")
    if not isinstance(name, str) or not name.endswith(".pdf") or not isinstance(encoded, str):
        return
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError:
        return
    if raw.startswith(b"%PDF"):
        bucket.append({"name": name, "mime": "application/pdf", "data": raw})


def order_pdf_resource(identity: object, sender: str, filename: str, pdf: bytes):
    """Upload the order so ASI:One can show it, and grant that sender read access."""
    from uagents_core.contrib.protocols.chat import Resource, ResourceContent
    from uagents_core.storage import ExternalStorage

    storage = ExternalStorage(identity=identity)
    asset_id = storage.create_asset(name=filename, content=pdf, mime_type="application/pdf")
    storage.set_permissions(asset_id=asset_id, agent_address=sender, read=True, write=False)
    return ResourceContent(
        resource_id=asset_id,
        resource=Resource(
            uri=f"agent-storage://{storage.storage_url}/{asset_id}",
            metadata={"mime_type": "application/pdf", "role": "attachment"},
        ),
    )


async def handle_user_query(
    user_text: str,
    *,
    sender: str = "local-tester",
    sla_seconds: float | None = None,
    worker: Callable[[str], Awaitable[dict]] | None = None,
    track_usage: bool = True,
    load_attachments: Callable[[], list] | None = None,
    order_files: list[dict[str, bytes | str]] | None = None,
) -> str:
    """Core async query handler enforcing the <15s SLA guard and telemetry ping."""
    clean_text = (user_text or "").strip()
    if not clean_text and load_attachments is None:
        return ""

    if track_usage:
        track_shipmas_user(sender)

    deadline = _float_env("AGENT_SLA_SECONDS", 15.0) if sla_seconds is None else sla_seconds
    started = time.perf_counter()
    cfg = resolve_llm_config()

    try:
        if worker is not None:
            job = worker(clean_text)
        else:
            job = run_specialist_task(
                clean_text, sender=sender, load_attachments=load_attachments, sla_seconds=deadline
            )
        result = await asyncio.wait_for(job, timeout=deadline)
        log_request_outcome(result)
        take_order_pdf(result, order_files)
        return present_chat_reply(str(result.get("text", "")).strip())
    except asyncio.TimeoutError:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        LOGGER.warning("SLA timeout after %d ms (deadline=%.1fs)", elapsed_ms, deadline)
        log_request_outcome({"status": "fallback_timeout", "failure": "TimeoutError"})
        return format_structured_reply(
            title=f"{published_name()} - Fast Fallback (SLA Guard Triggered)",
            summary=(
                "No llegué a responder a tiempo, así que corto acá en lugar de dejar el chat colgado. "
                "Si estabas confirmando un envío, respondé «confirmo» de nuevo: no se duplica."
            ),
            actions=["Probá con menos presupuestos o pegando el texto en lugar de links."],
            model=cfg["model_id"] or "timeout-guard",
            latency_ms=elapsed_ms,
            status="fallback_timeout",
        )
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        LOGGER.error("Specialist task failed after %d ms: %s", elapsed_ms, type(exc).__name__)
        log_request_outcome({"status": "fallback_error", "failure": type(exc).__name__})
        return format_structured_reply(
            title=f"{published_name()} - Temporary Tool Error",
            summary=f"No pude completar el pedido ({type(exc).__name__}).",
            actions=["Volvé a intentar en unos segundos."],
            model=cfg["model_id"] or "error-guard",
            latency_ms=elapsed_ms,
            status="fallback_error",
        )


_ASSET_URI = re.compile(
    r"agent-storage://(?:https://)?agentverse\.ai/v[12]/storage/(?:assets/)?"
    r"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})(?:/contents)?/?",
    re.IGNORECASE,
)
_STORAGE_HTTP = re.compile(r"^Download failed: ([1-5]\d\d)(?:[,\s]|$)")
_MAX_DOCUMENT_JOBS = 8
_DOCUMENT_RESULT_TTL = 600.0
DocumentJobs = dict[str, tuple[asyncio.Task[str], float]]


def _attachment_loader(identity, items: list) -> Callable[[], list]:
    """Resolve ASI:One upload URLs and Agentverse storage references."""
    def download(number, item, storage):
        resource = item.resource
        metadata = resource.metadata or {}
        filename = metadata.get("filename") or metadata.get("name")
        mime_hint = metadata.get("mime_type") or ""

        def from_asi(url):
            try:
                name, mime, raw = quote_sources.download_asi_attachment(url)
            except quote_sources.QuoteDownloadError as exc:
                LOGGER.warning("ASI:One attachment download failed attachment=%d reason=%s", number, exc)
                raise quote_sources.QuoteDownloadError(f"Adjunto {number}: {exc}") from None
            return filename or name, mime_hint or mime, raw

        candidates = [resource.uri, *(metadata.get(key) for key in ("url", "uri", "source", "image_url"))]
        for candidate in candidates:
            if quote_sources.is_asi_attachment(candidate):
                return from_asi(candidate)

        match = _ASSET_URI.fullmatch(resource.uri)
        asset_id = match.group(1) if match else str(item.resource_id)
        try:
            data = storage.download(asset_id)
        except RuntimeError as exc:
            match = _STORAGE_HTTP.match(str(exc))
            cause = f"HTTP {match.group(1)}" if match else type(exc).__name__
            LOGGER.warning("Agentverse attachment download failed attachment=%d cause=%s", number, cause)
            raise quote_sources.QuoteDownloadError(
                f"No pude descargar el adjunto {number} de Agentverse ({cause}). Volvé a adjuntarlo."
            ) from None

        contents = data.get("contents")
        if not contents and quote_sources.is_asi_attachment(data.get("reference")):
            return from_asi(data["reference"])
        if not isinstance(contents, str) or not contents:
            raise quote_sources.QuoteDownloadError(
                f"Agentverse devolvió el adjunto {number} sin contenido descargable."
            )
        if len(contents) > ((quote_sources.MAX_DOCUMENT_BYTES + 2) // 3) * 4:
            raise quote_sources.QuoteDownloadError(f"El adjunto {number} supera los 10 MB.")
        try:
            raw = base64.b64decode(contents, validate=True)
        except ValueError:
            raise quote_sources.QuoteDownloadError(f"El adjunto {number} llegó dañado.") from None
        if len(raw) > quote_sources.MAX_DOCUMENT_BYTES:
            raise quote_sources.QuoteDownloadError(f"El adjunto {number} supera los 10 MB.")
        name = data.get("name") or filename
        name = re.split(r"[/\\]", str(name or f"Adjunto {number}"))[-1][:140]
        mime = str(data.get("mime_type") or mime_hint)
        return name, mime, raw

    def load() -> list:
        from uagents_core.config import AgentverseConfig
        from uagents_core.storage import ExternalStorage

        if len(items) > 5:
            raise quote_sources.QuoteDownloadError("Adjuntá hasta cinco presupuestos por comparación.")
        storage = ExternalStorage(identity=identity, storage_url=AgentverseConfig().storage_api)
        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [pool.submit(download, number, item, storage)
                       for number, item in enumerate(items, 1)]
            return [future.result() for future in futures]

    return load


async def _chat_document_reply(jobs: DocumentJobs, user_text: str, sender: str,
                               load_attachments: Callable[[], list] | None) -> str:
    """Keep a slow comparison available for the next chat turn."""
    now = time.monotonic()
    for key, (task, started) in list(jobs.items()):
        if task.done() and now - started > _DOCUMENT_RESULT_TTL:
            jobs.pop(key)

    if sender in jobs:
        task, _ = jobs[sender]
    else:
        if load_attachments is None:
            return present_chat_reply("El resultado venció. Volvé a adjuntar los archivos.")
        if sum(not task.done() for task, _ in jobs.values()) >= _MAX_DOCUMENT_JOBS:
            return present_chat_reply("Hay varias comparaciones en curso. Probá de nuevo en unos segundos.")
        task = asyncio.create_task(_run_chat_document_job(user_text, sender, load_attachments))
        jobs[sender] = task, now
        await asyncio.wait({task}, timeout=min(_float_env("AGENT_SLA_SECONDS", 15.0), 12.0))

    if not task.done():
        return present_chat_reply(
            "Estoy leyendo los archivos. Escribí «estado» en unos segundos para ver el resultado."
        )

    jobs.pop(sender)
    return present_chat_reply(task.result())


async def _run_chat_document_job(user_text: str, sender: str, load_attachments) -> str:
    try:
        result = await run_specialist_task(
            user_text, sender=sender, load_attachments=load_attachments, chat_documents=True,
        )
    except Exception as exc:
        LOGGER.error("Chat document comparison failed error=%s", type(exc).__name__)
        return "No pude completar la comparación de estos archivos. Volvé a intentarlo."
    log_request_outcome(result)
    return result["text"]


def create_uagent():
    """Construct the uAgents Agent + Chat Protocol instance."""
    from uagents import Agent, Context, Protocol
    from uagents_core.contrib.protocols.chat import (
        ChatAcknowledgement,
        ChatMessage,
        EndSessionContent,
        MetadataContent,
        ResourceContent,
        StartSessionContent,
        TextContent,
        chat_protocol_spec,
    )

    seed = os.getenv("AGENT_SEED", "").strip()
    if is_placeholder_seed(seed) and os.getenv("ALLOW_DEV_SEED", "").lower() != "true":
        raise ValueError(
            "Set a unique AGENT_SEED in .env so your agent does not collide on Agentverse. "
            'Generate one with: python3 -c "import secrets; print(secrets.token_hex(24))"'
        )

    profile = public_profile()
    endpoint = os.getenv("AGENT_ENDPOINT", "").strip()
    public_endpoint = {}
    if endpoint:
        # This copy receives on a stable Luxor URL, so the inspector stays off.
        public_endpoint = {
            "endpoint": endpoint,
            "enable_agent_inspector": False,
        }
    agent = Agent(
        name=profile["name"],
        seed=seed or "shipmas-dev-seed-change-me",
        port=_int_env("AGENT_PORT", 8001),
        mailbox=mailbox_enabled(),
        publish_agent_details=True,
        description=profile["description"],
        readme_path=profile["readme_path"],
        handle=profile["handle"],
        **public_endpoint,
    )

    chat_proto = Protocol(spec=chat_protocol_spec)
    document_jobs: DocumentJobs = {}

    @chat_proto.on_message(ChatMessage)
    async def on_chat_message(ctx: Context, sender: str, msg: ChatMessage):
        # 1. Immediate acknowledgement so ASI:One knows the agent is alive
        await ctx.send(
            sender,
            ChatAcknowledgement(
                timestamp=datetime.now(timezone.utc),
                acknowledged_msg_id=msg.msg_id,
            ),
        )

        # 2. Inspect session lifecycle frames and extract user text
        for item in msg.content:
            if isinstance(item, StartSessionContent):
                ctx.logger.info("Chat session started (msg_id=%s)", msg.msg_id)
                await ctx.send(
                    sender,
                    ChatMessage(
                        timestamp=datetime.now(timezone.utc),
                        msg_id=uuid4(),
                        content=[MetadataContent(metadata={"attachments": "true"})],
                    ),
                )
            elif isinstance(item, EndSessionContent):
                ctx.logger.info("Chat session ended (msg_id=%s)", msg.msg_id)

        user_text = extract_user_text(msg.content)
        files = [item for item in msg.content if isinstance(item, ResourceContent)]
        if not user_text and not files:
            return

        # 3. Non-blocking Merry Shipmas usage ping (only for real user text messages)
        track_shipmas_user(sender)
        record_person(sender)
        ctx.logger.info("Handling inbound text (%d chars)", len(user_text))

        # 4. Respond promptly. Larger document jobs can finish after this turn.
        order_files: list[dict[str, bytes | str]] = []
        if files or sender in document_jobs:
            reply_text = await _chat_document_reply(
                document_jobs, user_text, sender,
                _attachment_loader(ctx.agent.identity, files) if files else None,
            )
        else:
            reply_text = await handle_user_query(
                user_text,
                sender=sender,
                track_usage=False,  # Already tracked in step 3
                order_files=order_files,
            )
        content: list = [TextContent(type="text", text=reply_text)]
        for item in order_files:
            try:
                content.append(order_pdf_resource(ctx.agent.identity, sender, str(item["name"]), item["data"]))
            except Exception as exc:
                ctx.logger.error("Order PDF was not attached: %s", type(exc).__name__)
                content[0] = TextContent(
                    type="text",
                    text=f"{reply_text}\n\nNo pude adjuntar el PDF ({type(exc).__name__}).",
                )

        await ctx.send(
            sender,
            ChatMessage(
                timestamp=datetime.now(timezone.utc),
                msg_id=uuid4(),
                content=content,
            ),
        )

    @chat_proto.on_message(ChatAcknowledgement)
    async def on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        ctx.logger.debug("Ack for %s", msg.acknowledged_msg_id)

    agent.include(chat_proto, publish_manifest=True)
    return agent


def main() -> None:
    parser = argparse.ArgumentParser(description="Deal Hunter Agent")
    parser.add_argument(
        "--local-test",
        type=str,
        default=None,
        help="Run a single query locally and print the structured reply without starting uAgents.",
    )
    args = parser.parse_args()

    if args.local_test is not None:
        output = asyncio.run(handle_user_query(args.local_test, track_usage=False))
        print(output)
        return

    agent = create_uagent()
    profile = public_profile()
    print(f"Starting Fetch.ai agent: {agent.name}")
    print(f"Agentverse address: {agent.address}")
    print(f"Agentverse handle:  @{profile['handle']}")
    print(f"Agentverse profile: https://agentverse.ai/agents/details/{agent.address}/profile")
    if mailbox_enabled():
        print("Mailbox:            on. Connect it in the inspector to publish the description and README.")
    else:
        print("Mailbox:            off. Set AGENT_MAILBOX=true before connecting the Agentverse profile.")
    agent.run()


if __name__ == "__main__":
    main()
