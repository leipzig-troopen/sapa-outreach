# Modifications

This folder is a modified copy of [Sellbird](https://github.com/ethanplusai/sellbird),
taken from commit `b9787e43dd06f75fb000b42aab8cd611fd93abb4`. It is not an official
Sellbird release and is not affiliated with or endorsed by the Sellbird project.
It stays under AGPL-3.0-only; see `LICENSE` and `NOTICE`.

## 2026-12-25

- Added the Follow-up page: people the owner should follow up personally, both
  those who answered and those who stayed silent (`sellbird/follow_up.py`).
- Taking a person over stops automatic email to them and their colleagues
  (`sellbird/state.py`, `sellbird/agents/sender.py`, `sellbird/agents/handler.py`).
- Added the `follow_up` settings (`sellbird/config.py`, `sellbird.yaml`), dashboard
  routes and screen (`sellbird/dashboard.py`, `sellbird/web/`), and tests.
- Removed files that only serve the upstream project: its GitHub workflows and
  templates, contributor documents, logo and screenshots. The README, CLAUDE.md and
  changelog were edited to match.
