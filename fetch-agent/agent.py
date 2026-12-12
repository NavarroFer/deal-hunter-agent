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
from datetime import datetime, timezone
from typing import Awaitable, Callable, Sequence
from uuid import uuid4

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

import deal_hunter
import feedback
from fetch_users_ping import track_shipmas_user
from llm_client import resolve_llm_config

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
    )


async def handle_user_query(
    user_text: str,
    *,
    sender: str = "local-tester",
    sla_seconds: float | None = None,
    worker: Callable[[str], Awaitable[dict]] | None = None,
    track_usage: bool = True,
    load_attachments: Callable[[], list] | None = None,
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
        reply = str(result.get("text", "")).strip()
        if not reply.startswith(deal_hunter.TITLE):
            reply = f"{deal_hunter.TITLE}\n\n{reply}"
        return reply
    except asyncio.TimeoutError:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        LOGGER.warning("SLA timeout after %d ms (deadline=%.1fs)", elapsed_ms, deadline)
        log_request_outcome({"status": "fallback_timeout", "failure": "TimeoutError"})
        return format_structured_reply(
            title="Deal Hunter Agent - Fast Fallback (SLA Guard Triggered)",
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
            title="Deal Hunter Agent - Temporary Tool Error",
            summary=f"No pude completar el pedido ({type(exc).__name__}).",
            actions=["Volvé a intentar en unos segundos."],
            model=cfg["model_id"] or "error-guard",
            latency_ms=elapsed_ms,
            status="fallback_error",
        )


def _attachment_loader(identity, items: list) -> Callable[[], list]:
    """Download chat attachments from Agentverse storage (never from a URL sent in the chat)."""

    def load() -> list:
        from uagents_core.storage import ExternalStorage

        storage = ExternalStorage(identity=identity)
        files = []
        for number, item in enumerate(items[:5], start=1):
            data = storage.download(str(item.resource_id))
            files.append((f"#{number}", data.get("mime_type", ""), base64.b64decode(data["contents"])))
        return files

    return load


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

    agent = Agent(
        name=os.getenv("AGENT_NAME", "shipmas-specialist"),
        seed=seed or "shipmas-dev-seed-change-me",
        port=_int_env("AGENT_PORT", 8001),
        mailbox=os.getenv("AGENT_MAILBOX", "true").lower() == "true",
    )

    chat_proto = Protocol(spec=chat_protocol_spec)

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
        ctx.logger.info("Handling inbound text (%d chars)", len(user_text))

        # 4. Run specialist workflow under the hard <15s SLA guard
        reply_text = await handle_user_query(
            user_text,
            sender=sender,
            track_usage=False,  # Already tracked in step 3
            load_attachments=_attachment_loader(ctx.agent.identity, files) if files else None,
        )

        await ctx.send(
            sender,
            ChatMessage(
                timestamp=datetime.now(timezone.utc),
                msg_id=uuid4(),
                content=[TextContent(type="text", text=reply_text)],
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
    print(f"Starting Fetch.ai agent: {agent.name}")
    print(f"Agentverse address: {agent.address}")
    print(f"Agentverse profile: https://agentverse.ai/agents/details/{agent.address}/profile")
    agent.run()


if __name__ == "__main__":
    main()
