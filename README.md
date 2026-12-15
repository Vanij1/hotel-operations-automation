# Hotel Operations Automation

An event-driven Python prototype for running daily hotel operations through the CBIT / Azzurro hotel assessment REST API. Built for the **Full-Stack Developer — AI Automation & Business Operations** assessment.

## Features

- **Room assignment:** selects clean, available rooms with capacity and accessibility constraints; considers certain free-text guest preferences.
- **Housekeeping:** tracks checkouts, prioritises dirty rooms, and coordinates two cleaners without sending them into occupied rooms.
- **Guest support:** classifies messages into the API's supported topics, responds promptly, and routes detected room faults to maintenance. Requests for refunds and detected safety risks are escalated; the agent does not approve refunds.
- **Maintenance:** tracks requests and available repair capacity.
- **Incident handling:** parses operational notices, blocks affected rooms, and relocates guests as necessary. During the final run, a live patch expanded a vertical water-leak exclusion from room 302 to rooms **102, 202, 302, and 402**.
- **Legacy API resilience:** rate-limited HTTP calls, error handling for transient failures, event cursor pagination and duplicate-event processing safeguards.
- **Observability:** local console/file logs and a SQLite record of received events. These files are intentionally excluded from version control.

## Technology

Python 3, [`requests`](https://requests.readthedocs.io/), built-in `sqlite3`, `logging`, `re`, and `unittest`. Runtime guest-message interpretation uses **rules and regular expressions, not an LLM**. AI tools were used during development.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m unittest discover -v
```

Start a hotel day on the assessment platform, then run:

```bash
python3 hotel.py
```

Enter the private assessment API key when prompted; alternatively, set `HOTEL_API_KEY` in your shell. **Never commit, share, or publish your API key.** The application makes outbound requests to the assessment service and requires a valid active assessment session.

The program runs locally and does not require deployment. Stop with Ctrl+C. It writes `hotel.log` and `hotel_events.sqlite` to the working directory; these may contain guest information and must remain private.

## Architecture

```text
Hotel API (events / bookings / rooms / status)
             |
   Rate-limited API client
             |
     Event/state processor ----- SQLite event log
             |
  +----------+-----------+---------------+----------------+
  |                      |               |                |
Room selection      Housekeeping     Guest messages   Notice response
  |                      |               |                |
/assign                /clean      /reply /repair       /assign /clean
```

The agent refreshes state from the API, processes events, derives required actions, and posts operations back to the hotel API. The `choose()`, `classify()`, `needs_repair()`, and `parse_notice()` functions contain major decision logic.

## Assessment results

| Run | Score | Notes |
|---|---:|---|
| Early practice | 33/100 | Initial baseline |
| Later practice | 95/100 (rounded) | Improved allocation, cleaning and notices |
| Best practice | 100/100 | All assessment categories |
| **Final run** | **77/100** | Room allocation **30/30**, cleaning **10/10**, notice **25/25**; guest preferences **3.8/15**, messages and repairs **8.4/20** |

### Final-run incident

A notice reported water coming through room 302's ceiling, affecting the vertically aligned rooms on each floor. A patch was applied during the live run to treat rooms 102, 202, 302 and 402 as unsafe. The agent relocated occupied guests and kept the affected rooms empty before the 16:55 hotel-time deadline, achieving **25/25** for the notice.

## Limitations and next steps

This is a timed assessment prototype, **not a production-ready hotel management system**. Rule-based guest interpretation missed indirect accessibility needs (e.g. crutches), phrases such as “two lowest levels,” an additional occupant implied by a partner, indirect compensation requests, and some multilingual faults. Further work would add an LLM-based understanding layer with deterministic validation and explicit human approval for safety and financial decisions, plus better state persistence, backoff/retry strategies, and integration testing against a mock hotel API.

## Privacy and security

The repository contains only the application source, tests, dependency specification, documentation, and `.gitignore`. API keys, local event databases, guest logs, Python bytecode, and backup files are excluded.
