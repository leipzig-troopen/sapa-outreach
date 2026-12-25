"""Who you should follow up yourself: people who answered and are waiting on
you, and people who stayed silent after every automatic email went out.

Taking someone over stops Sellbird's own email to them and to colleagues at
their company (StateManager.take_over; the Sender and Handler both ask).
Nothing here sends anything: the dashboard only opens your mail or WhatsApp.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sellbird.consent import normalise_phone

ACTIONS = ("take_over", "hand_back", "snooze", "done", "reopen", "note")
MAX_SNOOZE_DAYS = 90
# People who are finished or must not be contacted never appear.
_NEVER = {"opted_out", "bounced"}


def parse_time(value) -> datetime | None:
    """A stored time (naive UTC, "T" or a space between), or None."""
    try:
        t = datetime.fromisoformat(str(value or "").strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.astimezone(timezone.utc).replace(tzinfo=None) if t.tzinfo else t


def _thread(raw) -> list[dict]:
    try:
        messages = json.loads(raw or "[]")
    except (json.JSONDecodeError, TypeError):
        return []
    return [m for m in messages if isinstance(m, dict)] if isinstance(messages, list) else []


def whatsapp_number(phone: str) -> str:
    """Digits for a wa.me link from an E.164 number. An Indonesian landline
    has no WhatsApp, so only 62 8... counts there; '' when there is none."""
    digits = phone.lstrip("+")
    return "" if not digits or (digits.startswith("62") and not digits.startswith("628")) else digits


def _hidden(row: dict, now: datetime, last_in: datetime | None) -> bool:
    """You finished or postponed this, and nothing new has come in since."""
    if row.get("fu_status") not in ("done", "snoozed"):
        return False
    handled = parse_time(row.get("handled_at"))
    if last_in and handled and last_in > handled:
        return False
    if row["fu_status"] == "snoozed":
        until = parse_time(row.get("snooze_until"))
        return until is None or until > now
    return True


def _local_day(value: datetime):
    return value.replace(tzinfo=timezone.utc).astimezone().date()


async def _person(state, row: dict, country: str) -> dict:
    phone = normalise_phone(row.get("phone"), country)
    if phone and await state.phone_blocked(phone):
        phone = ""
    return {
        "prospect_id": row["id"], "email": row.get("email") or "", "phone": phone,
        "whatsapp": whatsapp_number(phone), "score": row.get("score") or 0,
        "name": " ".join(x for x in (row.get("first_name"), row.get("last_name")) if x),
        "company": row.get("company_name") or row.get("company") or "",
        "note": row.get("deal_notes") or "", "taken_over": bool(row.get("taken_over")),
    }


async def listing(state, settings, now: datetime | None = None) -> dict:
    """Both groups, ready to show. ``settings`` is a config.FollowUpConfig."""
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    country = settings.phone_country

    answered, seen = [], set()
    rows = await state.follow_up_replies()
    silent = await state.follow_up_silent((now - timedelta(days=settings.after_days)).isoformat())
    suppressed = await state.suppressed_among([r["email"] for r in rows + silent])

    for row in rows:   # newest conversation first, so the latest one speaks for a person
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        if row["status"] in _NEVER or (row["email"] or "").lower() in suppressed:
            continue
        thread = _thread(row["thread_json"])
        theirs = [m for m in thread if m.get("sender") == "prospect"]
        handed = row["convo_status"] == "needs_human"
        if not handed and (not theirs or thread[-1].get("sender") != "prospect"
                           or row["status"] == "meeting" or row["reply_queued"]):
            continue   # Sellbird answered, or its approved answer is on its way
        last_in = (parse_time(theirs[-1].get("timestamp")) if theirs else None) \
            or parse_time(row["convo_updated"])
        if _hidden(row, now, last_in):
            continue
        answered.append({
            **await _person(state, row, country), "group": "answered",
            "conversation_id": row["convo_id"], "intent": row["intent"] or "",
            "preview": str(theirs[-1].get("content") or "")[:600] if theirs else "",
            "subject": row["subject"] or "", "handed": handed, "draft": bool(row["draft_waiting"]),
            "since": last_in.isoformat() if last_in else "",
        })
    answered.sort(key=lambda r: r["since"] or "9999")

    waiting = [r for r in silent
               if r["status"] not in _NEVER and (r["email"] or "").lower() not in suppressed
               and not _hidden(r, now, None)]
    people = [{**await _person(state, r, country), "group": "silent", "emails_sent": r["emails_sent"],
               "subject": r["subject"] or "", "since": r["last_sent"],
               "due": r["fu_status"] == "snoozed"} for r in waiting]
    # What you already started or asked to be reminded of comes first.
    people.sort(key=lambda r: (not r["taken_over"], not r["due"], not r["phone"], -r["score"], r["since"]))
    handled_today = sum(1 for t in await state.follow_up_silent_handled()
                        if (when := parse_time(t)) and _local_day(when) == _local_day(now))
    left = max(0, settings.daily_limit - handled_today)
    return {
        "answered": answered, "silent": people[:left], "silent_later": len(people[left:]),
        "handled_today": handled_today, "daily_limit": settings.daily_limit,
        "after_days": settings.after_days, "done": await state.follow_up_done(),
    }


async def act(state, prospect_id: str, action: str, *, group: str = "", days: int = 0,
              note: str = "", now: datetime | None = None) -> dict:
    """Do one thing for one person. Returns {"cancelled": emails stopped}."""
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    cancelled = 0
    if action == "take_over":
        cancelled = await state.take_over(prospect_id)
    elif action == "hand_back":
        await state.follow_up_hand_back(prospect_id)
    elif action == "snooze":
        await state.set_follow_up(prospect_id, status="snoozed", grp=group, handled_at=now.isoformat(),
                                  snooze_until=(now + timedelta(days=days)).isoformat())
    elif action == "done":
        await state.set_follow_up(prospect_id, status="done", grp=group,
                                  handled_at=now.isoformat(), snooze_until="")
        await state.follow_up_close(prospect_id)
    elif action == "reopen":
        await state.set_follow_up(prospect_id, status="open", handled_at="", snooze_until="")
        await state.follow_up_reopen(prospect_id)
    elif action == "note":
        await state.set_deal(prospect_id, notes=note)
    else:
        raise ValueError(f"unknown action {action!r}")
    if action != "note":
        await state.log_action("follow_up", "user", {
            "prospect_id": prospect_id, "action": action, "cancelled": cancelled})
    return {"cancelled": cancelled}
