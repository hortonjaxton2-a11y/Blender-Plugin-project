#!/usr/bin/env python3
"""Export Codex and Antigravity conversation records into sanitized Markdown.

Why: the research workspace keeps its code and reports in git, but the actual
human/agent dialogue lives in each tool's private store. This script renders
the visible messages (user + assistant) so that a new collaborator -- human,
or a web LLM that can only read the repository -- can recover the reasoning
history. Tool calls, command output and internal reasoning are intentionally
omitted: they are large, noisy, and may contain machine-local secrets.

The script is read-only with respect to the agent stores; it only writes under
--out (default: <repo>/logs).
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

LOCAL_TZ = timezone(timedelta(hours=8))  # Asia/Shanghai, no DST


def sanitize(text: str) -> str:
    home = Path.home()
    # 不用尖括号做占位符：Markdown 会把 <...> 当成 HTML 标签而吞掉内容。
    text = text.replace(str(home), "%USERPROFILE%")
    text = text.replace(str(home).replace("\\", "/"), "%USERPROFILE%")
    text = re.sub(r"(?i)\bwxid_[0-9a-z]+", "%WXID%", text)
    text = re.sub(r"github_pat_[A-Za-z0-9_]{20,}", "[REDACTED_TOKEN]", text)
    text = re.sub(r"gh[pousr]_[A-Za-z0-9]{20,}", "[REDACTED_TOKEN]", text)
    text = re.sub(r"sk-[A-Za-z0-9_-]{20,}", "[REDACTED_TOKEN]", text)
    text = re.sub(r"AKIA[0-9A-Z]{16}", "[REDACTED_TOKEN]", text)
    text = re.sub(r"(?i)bearer\s+[A-Za-z0-9._~+/-]{20,}", "Bearer [REDACTED_TOKEN]", text)
    text = re.sub(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----",
                  "[REDACTED_PRIVATE_KEY]", text)
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[EMAIL]", text)
    return text


def ts_local(value):
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value
    return dt.astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M")


WRAPPER_TAGS = ("environment_context", "user_instructions")
CODEX_SKIP_PREFIX = (
    "# AGENTS.md instructions",
    "<environment_context>",
    "<user_instructions>",
    "<command-name>",
)


def clean_codex_user(text: str):
    for tag in WRAPPER_TAGS:
        text = re.sub(rf"<{tag}>[\s\S]*?</{tag}>", "", text)
    text = re.sub(r"<command-name>[\s\S]*?</command-args>\s*", "", text)
    text = re.sub(r"^\s*# AGENTS\.md instructions[\s\S]*?</INSTRUCTIONS>\s*", "", text)
    marker = "## My request:"
    if marker in text:
        text = text[text.index(marker) + len(marker):]
    text = text.strip()
    return text or None


def message_text(payload: dict):
    parts = []
    images = 0
    for c in payload.get("content") or []:
        if not isinstance(c, dict):
            continue
        ctype = c.get("type")
        if ctype in ("input_text", "output_text", "text"):
            parts.append(c.get("text") or "")
        elif ctype in ("input_image", "image"):
            images += 1
    body = "\n".join(p for p in parts if p).strip()
    # 去掉 Codex 界面注入的内部标记
    body = re.sub(r"<oai-mem-citation>[\s\S]*?</oai-mem-citation>", "", body)
    body = re.sub(r"<external_codex_apps_open_page>[\s\S]*?</external_codex_apps_open_page>", "", body)
    body = body.strip()
    if images:
        body = (body + "\n\n" if body else "") + f"[图片附件 x{images}，已省略]"
    return body


def iter_codex(path: Path):
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def export_codex(path: Path, out_dir: Path, dry: bool):
    meta = {}
    messages = []
    tool_calls = 0
    for obj in iter_codex(path):
        typ = obj.get("type")
        payload = obj.get("payload") or {}
        if typ == "session_meta" and not meta:
            meta = payload
        elif typ == "response_item":
            ptype = payload.get("type")
            if ptype in ("custom_tool_call", "function_call", "local_shell_call"):
                tool_calls += 1
            elif ptype == "message":
                role = payload.get("role")
                if role not in ("user", "assistant"):
                    continue
                body = message_text(payload)
                if role == "user":
                    body = clean_codex_user(body) or ""
                if not body:
                    continue
                messages.append({"role": role, "ts": obj.get("timestamp"), "body": body})
    cwd = meta.get("cwd") or ""
    sid = meta.get("id") or path.stem
    start = meta.get("timestamp") or ""
    if not messages:
        return None
    counts = {"user": sum(m["role"] == "user" for m in messages),
              "assistant": sum(m["role"] == "assistant" for m in messages)}
    local_start = ts_local(start)
    day = local_start[:10] if local_start else "undated"
    out = out_dir / "codex" / f"{day}_{sid[:8]}.md"
    chars = sum(len(m["body"]) for m in messages)
    if dry:
        return {"out": out, "messages": counts, "tool_calls": tool_calls, "chars": chars}

    header = [
        "---",
        "agent: codex",
        f"session: {sid}",
        f"workspace: {sanitize(cwd)}",
        f"started: {local_start}",
        f"messages: {counts['user']} user / {counts['assistant']} assistant",
        f"tool_calls_omitted: {tool_calls}",
        f"source: {sanitize(str(path))}",
        "---",
        "",
        f"# Codex 会话 {sid[:8]}（{local_start}）",
        "",
        "> 由 scripts/export_agent_logs.py 从 Codex 本地会话库导出。仅保留用户与助手的可见消息；",
        "> 工具调用、命令输出、图片附件与内部推理已省略。时间为 Asia/Shanghai (UTC+8)。",
        "",
        "",
    ]
    body = [f"## {'用户' if m['role'] == 'user' else '助手'} · {ts_local(m['ts'])}\n\n{m['body']}\n"
            for m in messages]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(sanitize("\n".join(header) + "\n".join(body)), encoding="utf-8")
    return {"out": out, "messages": counts, "tool_calls": tool_calls, "chars": chars}


def clean_ag_user(text: str):
    m = re.search(r"<USER_REQUEST>([\s\S]*?)</USER_REQUEST>", text)
    if m:
        text = m.group(1)
    for tag in ("ADDITIONAL_METADATA", "USER_SETTINGS_CHANGE", "USER_INFORMATION",
                "SYSTEM_INFORMATION"):
        text = re.sub(rf"<{tag}>[\s\S]*?</{tag}>", "", text)
    return text.strip()


def export_antigravity(conv_dir: Path, out_dir: Path, dry: bool):
    logs = conv_dir / ".system_generated" / "logs"
    transcript = logs / "transcript.jsonl"
    if not transcript.exists():
        transcript = logs / "transcript_full.jsonl"
    if not transcript.exists():
        return None
    messages = []
    model = None
    tool_calls = 0
    with transcript.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            typ = obj.get("type")
            if typ == "USER_INPUT":
                body = clean_ag_user(obj.get("content") or "")
                if body:
                    messages.append({"role": "user", "ts": obj.get("created_at"), "body": body})
            elif typ == "PLANNER_RESPONSE":
                model = obj.get("model") or model
                tool_calls += len(obj.get("tool_calls") or [])
                body = (obj.get("content") or "").strip()
                if body:
                    messages.append({"role": "assistant", "ts": obj.get("created_at"), "body": body})
    if not messages:
        return None
    counts = {"user": sum(m["role"] == "user" for m in messages),
              "assistant": sum(m["role"] == "assistant" for m in messages)}
    start = messages[0]["ts"] or ""
    day = ts_local(start)[:10]
    sid = conv_dir.name
    out = out_dir / "antigravity" / f"{day}_{sid[:8]}.md"
    chars = sum(len(m["body"]) for m in messages)
    if dry:
        return {"out": out, "messages": counts, "tool_calls": tool_calls, "chars": chars}
    header = [
        "---",
        "agent: antigravity",
        f"conversation: {sid}",
        f"model: {model or 'unknown'}",
        f"started: {ts_local(start)}",
        f"messages: {counts['user']} user / {counts['assistant']} assistant",
        f"tool_calls_omitted: {tool_calls}",
        f"source: {sanitize(str(transcript))}",
        "---",
        "",
        f"# Antigravity 会话 {sid[:8]}（{ts_local(start)}）",
        "",
        "> 由 scripts/export_agent_logs.py 从 Antigravity 本地会话库导出。仅保留用户与助手的最终可见文本；",
        "> 工具调用、执行输出与内部思考已省略。时间为 Asia/Shanghai (UTC+8)。",
        "",
        "",
    ]
    body = [f"## {'用户' if m['role'] == 'user' else '助手'} · {ts_local(m['ts'])}\n\n{m['body']}\n"
            for m in messages]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(sanitize("\n".join(header) + "\n".join(body)), encoding="utf-8")
    return {"out": out, "messages": counts, "tool_calls": tool_calls, "chars": chars}


def main() -> int:
    here = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=here)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    repo = args.repo.resolve()
    out_dir = (args.out or repo / "logs").resolve()
    home = Path.home()

    codex_files = sorted((home / ".codex" / "sessions").glob("**/rollout-*.jsonl"))
    selected = []
    for path in codex_files:
        cwd = ""
        thread = ""
        source = None
        for obj in iter_codex(path):
            if obj.get("type") == "session_meta":
                payload = obj.get("payload") or {}
                cwd = payload.get("cwd") or ""
                thread = payload.get("thread_source") or ""
                source = payload.get("source")
                break
        # skip Codex's internal safety-review subagents: they are not human dialogue
        if thread == "guardian_review" or (isinstance(source, dict) and "subagent" in source):
            continue
        if cwd and (str(repo) in cwd or cwd.rstrip("\\/").endswith("new project")):
            selected.append(path)

    results = []
    for path in selected:
        res = export_codex(path, out_dir, args.dry_run)
        if res:
            results.append(("codex", res))

    brain = home / ".gemini" / "antigravity" / "brain"
    for conv in sorted(brain.glob("*")):
        if not conv.is_dir():
            continue
        transcript = conv / ".system_generated" / "logs" / "transcript.jsonl"
        if not transcript.exists():
            transcript = conv / ".system_generated" / "logs" / "transcript_full.jsonl"
        if not transcript.exists():
            continue
        text = transcript.read_text(encoding="utf-8", errors="replace")
        if str(repo).lower() not in text.lower() and "Blender-Plugin-project" not in text:
            continue
        res = export_antigravity(conv, out_dir, args.dry_run)
        if res:
            results.append(("antigravity", res))

    total_chars = 0
    for agent, res in results:
        total_chars += res["chars"]
        print(f"{agent:12s} {res['messages']['user']:3d}u/{res['messages']['assistant']:3d}a "
              f"tools={res['tool_calls']:4d} chars={res['chars']:9d} -> {res['out'].name}")
    print(f"{len(results)} sessions, {total_chars/1024/1024:.1f} MB text")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
