import os
import uuid
import logging
from datetime import datetime
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from anthropic import AsyncAnthropic
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("webhook")

app = FastAPI()
claude = AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))


# --- Schemas ---

class WebhookPayload(BaseModel):
    source: str
    guest_name: str
    message: str
    timestamp: datetime  # auto-rejects malformed timestamp strings at parse time
    booking_ref: str
    property_id: str


class UnifiedMessage(BaseModel):
    message_id: str
    source: str
    guest_name: str
    message_text: str
    timestamp: datetime
    booking_ref: str
    property_id: str
    query_type: str = ""


class WebhookResponse(BaseModel):
    message_id: str
    query_type: str
    drafted_reply: str
    confidence_score: float
    action: str


# --- Constants ---

PROPERTY_CONTEXT = """
Property: Villa B1, Assagao, North Goa
Bedrooms: 3 | Max guests: 6 | Private pool: Yes
Check-in: 2pm | Check-out: 11am
Base rate: INR 18,000 per night (up to 4 guests)
Extra guest: INR 2,000 per night per person
WiFi password: Nistula@2024
Caretaker: Available 8am to 10pm
Chef on call: Yes, pre-booking required
Availability April 20-24: Available
Cancellation: Free up to 7 days before check-in
""".strip()

CATEGORIES = [
    "pre_sales_availability",
    "pre_sales_pricing",
    "post_sales_checkin",
    "special_request",
    "complaint",
    "general_enquiry",
]

SYSTEM_PROMPT = """You are a guest communication assistant for Nistula, a luxury villa rental company.

Your job is to:
1. Classify the guest's message into the correct query type.
2. Draft a warm, professional reply using only information from the property context provided.
3. Assign a confidence score (0.0 to 1.0) reflecting how completely the property context answers the guest's question.

Confidence scoring guide:
- 0.85 – 1.0: The context fully and directly answers the question. No inference needed.
- 0.60 – 0.84: The context partially answers it. Some reasonable inference is required.
- 0.00 – 0.59: The context does not cover this. A human must respond.

Never invent information not present in the property context.
Keep replies concise, friendly, and on-brand for a luxury hospitality brand."""


def normalise(payload: WebhookPayload, message_id: str) -> UnifiedMessage:
    """Normalise the raw channel payload into the unified internal schema."""
    return UnifiedMessage(
        message_id=message_id,
        source=payload.source,
        guest_name=payload.guest_name,
        message_text=payload.message,
        timestamp=payload.timestamp,
        booking_ref=payload.booking_ref,
        property_id=payload.property_id,
    )


def resolve_action(query_type: str, confidence: float) -> str:
    """
    Determine the routing action.
    Complaints are always escalated regardless of confidence score.
    """
    if query_type == "complaint" or confidence < 0.60:
        return "escalate"
    if confidence >= 0.85:
        return "auto_send"
    return "agent_review"


# --- Tool schema for forced structured output ---

ROUTE_MESSAGE_TOOL = {
    "name": "route_message",
    "description": "Classify the guest message, draft a reply, and assign a confidence score.",
    "input_schema": {
        "type": "object",
        "properties": {
            "query_type": {
                "type": "string",
                "enum": CATEGORIES,
                "description": "The category that best describes the guest's message.",
            },
            "confidence_score": {
                "type": "number",
                "description": "How completely the property context answers this message (0.0 to 1.0).",
            },
            "drafted_reply": {
                "type": "string",
                "description": "A warm, professional reply to send to the guest.",
            },
        },
        "required": ["query_type", "confidence_score", "drafted_reply"],
    },
}


# --- Endpoint ---

@app.post("/webhook/message", response_model=WebhookResponse)
async def process_webhook(payload: WebhookPayload):
    msg_id = str(uuid.uuid4())

    # Step 1: Normalise into unified schema
    unified = normalise(payload, msg_id)

    # Step 2: Build the user-facing prompt from the normalised message
    user_prompt = (
        f"Property context:\n{PROPERTY_CONTEXT}\n\n"
        f"Guest name: {unified.guest_name}\n"
        f"Message: {unified.message_text}"
    )

    try:
        # Step 3: Call Claude with a system prompt + forced tool use for structured output
        res = await claude.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=[ROUTE_MESSAGE_TOOL],
            tool_choice={"type": "tool", "name": "route_message"},
            messages=[{"role": "user", "content": user_prompt}],
        )

        # Step 4: Extract tool output — tool_choice forces exactly one tool_use block
        tool_data = next((b.input for b in res.content if b.type == "tool_use"), None)
        if not tool_data:
            raise ValueError("Claude did not return a tool_use block")

        q_type = tool_data["query_type"]
        conf = float(tool_data["confidence_score"])
        reply = tool_data["drafted_reply"]

        # Step 5: Resolve routing action
        action = resolve_action(q_type, conf)

        logger.info(
            f"[{msg_id}] source={unified.source} type={q_type} "
            f"conf={conf:.2f} action={action}"
        )

        return WebhookResponse(
            message_id=msg_id,
            query_type=q_type,
            drafted_reply=reply,
            confidence_score=conf,
            action=action,
        )

    except Exception as e:
        logger.error(f"[{msg_id}] Failed to process message: {e}")
        raise HTTPException(status_code=500, detail="Server error processing message")
