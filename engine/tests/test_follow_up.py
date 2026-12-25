"""The Follow-up page: who you should handle yourself, and that taking someone
over really stops Sellbird's own email."""

import asyncio
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from sellbird import agent_policy, follow_up
from sellbird.agents.sender import Sender
from sellbird.config import FollowUpConfig
from sellbird.state import TAKEN_OVER_REASON, StateManager
from tests.test_dashboard_signals import client  # noqa: F401  (fixture)

NOW = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def ago(days=0, hours=0):
    return (NOW - timedelta(days=days, hours=hours)).isoformat()


class World:
    def __init__(self, path):
        self.path, self.n = str(path), 0
        self.state = StateManager(self.path)
        asyncio.run(self.state.init_db())

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.path)
        try:
            rows = conn.execute(query, params).fetchall()
            conn.commit()
            return rows
        finally:
            conn.close()

    def person(self, pid, status="contacted", **f):
        f = {"email": f"{pid}@{pid}.example", "company": f"Sekolah {pid}", "email_status": "verified", **f}
        cols = ["id", "status", *f]
        self.sql(f"INSERT INTO prospects ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                 (pid, status, *f.values()))

    def mail(self, pid, status="sent", days=5, kind="sequence", convo="", approved_by=""):
        self.n += 1
        self.sql("INSERT INTO outbox (id, prospect_id, campaign_id, conversation_id, kind, step, to_email, "
                 "subject, body, status, sent_at, send_at, approved_by) VALUES (?,?,'k',?,?,?,?,'halo','isi',?,?,?,?)",
                 (f"o{self.n}", pid, convo, kind, self.n, f"{pid}@{pid}.example", status,
                  ago(days) if status == "sent" else None, ago(days), approved_by))
        return f"o{self.n}"

    def convo(self, pid, *messages, status="open", intent="question"):
        thread = [{"sender": s, "content": c, "timestamp": t} for s, c, t in messages]
        self.sql("INSERT INTO conversations (id, prospect_id, thread_json, intent, status, updated_at) "
                 "VALUES (?,?,?,?,?,?)", (f"c-{pid}", pid, json.dumps(thread), intent, status, messages[-1][2]))

    def list(self, now=NOW, **settings):
        return asyncio.run(follow_up.listing(self.state, FollowUpConfig(**settings), now))

    def act(self, pid, action, now=NOW, **kw):
        return asyncio.run(follow_up.act(self.state, pid, action, now=now, **kw))

    def ids(self, group, **kw):
        return [r["prospect_id"] for r in self.list(**kw)[group]]


@pytest.fixture
def w(tmp_path):
    return World(tmp_path / "s.db")


# ── Answered ──

def test_a_reply_waiting_on_you_is_listed_longest_wait_first(w):
    for pid, hours in (("a", 2), ("b", 30)):
        w.person(pid, "replied")
        w.convo(pid, ("prospect", "Berapa biayanya?", ago(hours=hours)))
    data = w.list()
    assert [r["prospect_id"] for r in data["answered"]] == ["b", "a"]
    assert data["answered"][0]["preview"] == "Berapa biayanya?"


def test_a_reply_sellbird_answered_or_is_about_to_is_not_listed(w):
    w.person("a", "replied")
    w.convo("a", ("prospect", "Halo", ago(hours=3)), ("sellbird", "Halo juga", ago(hours=1)))
    w.person("b", "replied")
    w.convo("b", ("prospect", "Halo", ago(hours=3)))
    w.mail("b", "approved", kind="reply", convo="c-b")
    assert w.ids("answered") == []


def test_one_handed_to_you_stays_listed_and_a_waiting_draft_is_flagged(w):
    w.person("a", "replied")
    w.convo("a", ("prospect", "Halo", ago(hours=3)), ("sellbird", "Ya", ago(hours=1)), status="needs_human")
    w.person("b", "replied")
    w.convo("b", ("prospect", "Halo", ago(hours=2)))
    w.mail("b", "pending_review", kind="reply", convo="c-b")
    rows = {r["prospect_id"]: r for r in w.list()["answered"]}
    assert rows["a"]["handed"] and not rows["a"]["draft"] and rows["b"]["draft"]


# ── Silent ──

def test_silent_only_after_every_email_went_out_and_three_quiet_days(w):
    w.person("ready"); w.mail("ready", days=9); w.mail("ready", days=4)
    w.person("recent"); w.mail("recent", days=9); w.mail("recent", days=2)
    w.person("queued"); w.mail("queued", days=9); w.mail("queued", "approved")
    w.person("draft"); w.mail("draft", days=9); w.mail("draft", "pending_review")
    w.person("never")
    data = w.list()
    assert [(r["prospect_id"], r["emails_sent"]) for r in data["silent"]] == [("ready", 2)]


def test_opted_out_bounced_and_suppressed_people_never_appear(w):
    w.person("a", "opted_out"); w.mail("a")
    w.convo("a", ("prospect", "Jangan kirim lagi", ago(1)), status="needs_human")
    w.person("b", "bounced"); w.mail("b")
    w.person("c", email_status="invalid"); w.mail("c")
    w.person("d"); w.mail("d")
    asyncio.run(w.state.add_suppression("domain", "d.example"))
    w.person("e", "replied"); w.convo("e", ("prospect", "Hai", ago(1)))
    asyncio.run(w.state.add_suppression("address", "e@e.example"))
    data = w.list()
    assert data["answered"] == [] and data["silent"] == []


def test_phone_first_then_score_and_ten_a_day(w):
    for i in range(14):
        w.person(f"p{i:02d}", score=i); w.mail(f"p{i:02d}")
    w.person("tel", phone="0812-3456-7890", score=0); w.mail("tel")
    data = w.list()
    ids = [r["prospect_id"] for r in data["silent"]]
    assert ids[:3] == ["tel", "p13", "p12"] and len(ids) == 10 and data["silent_later"] == 5
    w.act("tel", "done", group="silent")
    w.act("p13", "snooze", group="silent", days=3)
    data = w.list()
    assert len(data["silent"]) == 8 and data["handled_today"] == 2      # not refilled the same day
    assert len(w.list(now=NOW + timedelta(days=1, hours=1))["silent"]) == 10
    w.act("tel", "reopen")
    assert w.ids("silent")[0] == "tel"


def test_phone_numbers(w):
    for pid, phone in (("hp", "0812-3456-7890"), ("kantor", "(021) 555 0100"), ("rusak", "tanya TU"),
                       ("blok", "081234567899")):
        w.person(pid, phone=phone); w.mail(pid)
    asyncio.run(w.state.block_phone("+6281234567899"))
    rows = {r["prospect_id"]: (r["phone"], r["whatsapp"]) for r in w.list()["silent"]}
    assert rows == {"hp": ("+6281234567890", "6281234567890"), "kantor": ("+62215550100", ""),
                    "rusak": ("", ""), "blok": ("", "")}


# ── What you do about them ──

def test_a_new_reply_brings_back_someone_done_or_snoozed(w):
    for pid in ("a", "b"):
        w.person(pid, "replied")
        w.convo(pid, ("prospect", "Halo", ago(1)))
    w.act("a", "done", group="answered")
    w.act("b", "snooze", group="answered", days=7)
    assert w.ids("answered") == []
    assert w.sql("SELECT status FROM conversations WHERE id = 'c-a'") == [("closed",)]
    later = (NOW + timedelta(hours=2)).isoformat()
    w.sql("INSERT INTO conversations (id, prospect_id, thread_json, status, updated_at) VALUES ('new','a',?,'open',?)",
          (json.dumps([{"sender": "prospect", "content": "Jadi?", "timestamp": later}]), later))
    w.sql("UPDATE conversations SET thread_json = ? WHERE id = 'c-b'",
          (json.dumps([{"sender": "prospect", "content": "Jadi?", "timestamp": later}]),))
    assert sorted(w.ids("answered", now=NOW + timedelta(hours=3))) == ["a", "b"]


def test_a_snooze_ends_on_its_day(w):
    w.person("a"); w.mail("a")
    w.act("a", "snooze", group="silent", days=3)
    assert w.ids("silent", now=NOW + timedelta(days=2)) == []
    [row] = w.list(now=NOW + timedelta(days=3, minutes=1))["silent"]
    assert row["due"]


def test_done_can_be_taken_back(w):
    w.person("a", "replied"); w.convo("a", ("prospect", "Halo", ago(1)))
    w.act("a", "done", group="answered")
    assert [d["prospect_id"] for d in w.list()["done"]] == ["a"]
    w.act("a", "reopen")
    assert w.ids("answered") == ["a"] and w.list()["done"] == []


def test_taking_over_cancels_their_email_and_their_colleagues_but_nobody_elses(w):
    w.sql("INSERT INTO companies (id, name) VALUES ('s1', 'SMP Contoh')")
    # Gmail addresses at one school are colleagues by company, never by gmail.com.
    w.person("a", company_id="s1", email="a@gmail.com"); w.person("b", company_id="s1", email="b@gmail.com")
    w.person("x", email="x@gmail.com")
    mine, reply, theirs, other = (w.mail("a", "approved"), w.mail("a", "pending_review", kind="reply"),
                                  w.mail("b", "pending_review"), w.mail("x", "approved"))
    assert w.act("a", "take_over")["cancelled"] == 3
    status = dict(w.sql("SELECT id, status FROM outbox"))
    assert [status[i] for i in (mine, reply, theirs, other)] == ["cancelled"] * 3 + ["approved"]
    taken = lambda p: asyncio.run(w.state.taken_over(p))  # noqa: E731
    assert taken("a") and taken("b") and not taken("x")
    w.act("a", "hand_back")
    assert not taken("a") and not taken("b")
    assert dict(w.sql("SELECT id, status FROM outbox"))[mine] == "cancelled"   # never revived


def test_the_sender_refuses_mail_queued_after_a_takeover(w, monkeypatch):
    async def no_sync(*a):
        return None
    monkeypatch.setattr("sellbird.agents.sender.sync_sending_mode", no_sync)
    w.person("a")
    w.act("a", "take_over")
    sender = SimpleNamespace(state=w.state, config=None)
    person = asyncio.run(w.state.get_prospect_by_email("a@a.example"))
    for kind, by in (("sequence", "you"), ("sequence", "autopilot"), ("reply", "autopilot")):
        item = {"to_email": "a@a.example", "kind": kind, "approved_by": by, "step": 2}
        assert asyncio.run(Sender._blocked(sender, item, person, False)) == ("cancelled", TAKEN_OVER_REASON)


# ── The dashboard ──

def test_routes(client):
    w = World(client.db_path)
    w.person("a"); w.mail("a", days=5)
    data = client.get("/api/follow-ups").json()
    assert [r["prospect_id"] for r in data["silent"]] == ["a"]
    today = client.get("/api/today").json()
    assert today["stats"]["follow_ups"] == 1
    assert any(i["key"] == "follow-ups" and i["tab"] == "followup" for i in today["items"])

    post = lambda body, pid="a": client.post(f"/api/follow-ups/{pid}", json=body)  # noqa: E731
    assert post({"action": "note", "note": "Telepon TU"}).json()["success"]
    assert client.get("/api/follow-ups").json()["silent"][0]["note"] == "Telepon TU"
    assert post({"action": "delete"}).status_code == 400
    assert post([]).status_code == 400
    for days in (0, 91, "3", True):
        assert post({"action": "snooze", "days": days}).status_code == 400
    assert post({"action": "done"}, "nobody").status_code == 404
    assert post({"action": "done", "group": "silent"}).json()["success"]
    assert client.get("/api/follow-ups").json()["silent"] == []


def test_the_agent_cannot_act_on_follow_ups():
    assert not agent_policy.agent_may("POST", "/api/follow-ups/a")


def test_a_reply_after_a_takeover_comes_to_you_without_a_draft(w, monkeypatch):
    from tests.test_outbox_native import FakeProvider, make_handler
    w.person("a"); w.mail("a")
    w.act("a", "take_over")
    handler, drafted = make_handler(w.state, FakeProvider()), []

    async def _gen(*a, **k):
        drafted.append(1)
        return "Happy to help."

    async def _intent(*a, **k):
        return "question"
    monkeypatch.setattr(handler, "_generate_response", _gen)
    monkeypatch.setattr(handler, "_classify_intent", _intent)
    asyncio.run(handler._process_reply("a@a.example", "Berapa biayanya?", "u1"))
    assert drafted == []
    [row] = w.list(now=NOW + timedelta(hours=1))["answered"]
    assert row["handed"] and row["taken_over"] and row["preview"] == "Berapa biayanya?"
