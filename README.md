# Nistula Webhook Assessment

Backend service for routing incoming Nistula guest messages. Built with FastAPI and the Anthropic SDK.

## Setup

1. Clone and setup venv:
   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install fastapi uvicorn pydantic anthropic python-dotenv requests
   ```

2. Copy `.env.example` to `.env` and add your Anthropic API key:
   ```bash
   cp .env.example .env
   ```

3. Run the dev server:
   ```bash
   uvicorn app.main:app --reload
   ```

4. In a new terminal, run the tests:
   ```bash
   python test_webhook.py
   ```

---

## Project Structure

```
nistula-technical-assessment/
├── README.md
├── .env.example
├── .gitignore
├── schema.sql
├── thinking.md
├── test_webhook.py
└── app/
    ├── __init__.py
    └── main.py
```

---

## Confidence Scoring & Routing Logic

Claude determines the confidence score (0.0 to 1.0) based on how well the
property context actually answers the guest's question. The model is prompted
to reason about whether the context fully covers the query, partially covers
it, or misses it entirely.

| Score Range  | Meaning                                        | Action         |
|--------------|------------------------------------------------|----------------|
| > 0.85       | Context fully answers the question             | `auto_send`    |
| 0.60 – 0.85  | Needs some inference or human judgement        | `agent_review` |
| < 0.60       | Context doesn't cover it — human must respond  | `escalate`     |

**Override rule:** Any message classified as `complaint` is hard-routed to
`escalate` regardless of confidence score. A dissatisfied guest should never
receive an AI-only response, no matter how well the context matches.

---

## Normalization

Every inbound payload is normalised into a `UnifiedMessage` schema before
being passed to the AI layer. This decouples the source-channel format from
the AI processing logic, making it straightforward to add new channels
(e.g. `booking_com`, `instagram`) without touching the Claude integration.

---

## Error Handling

- Malformed `timestamp` strings are rejected at the Pydantic layer before
  any processing starts.
- If the Claude API fails to return a valid tool response, the error is
  logged and a `500` is returned — the message is never silently dropped.
- All errors are logged with the `message_id` for traceability.
