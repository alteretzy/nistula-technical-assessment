### A. The Immediate Response

**Drafted Message:**

> "Hi, I'm so sorry about the hot water issue, especially with guests arriving for breakfast soon. I've just sent an urgent alert to our on-call caretaker and property manager — someone will reach out to you shortly to get this resolved. I've also flagged your refund request so it's the first thing management reviews in the morning. We'll make this right."

**Why:** At 3 AM, an angry guest doesn't want an AI arguing with them or making financial promises that aren't ours to make. The goal is pure de-escalation: acknowledge the problem, confirm that real humans have been alerted, and defer the refund conversation to the morning shift where it can be handled properly.

---

### B. The System Design

1. **Trigger:** The webhook receives the payload. Claude classifies it as a `complaint`, which hard-routes the action to `escalate` regardless of confidence score.
2. **Alert:** The backend publishes an urgent event to PagerDuty/Twilio, which triggers an automated phone call to the night-shift caretaker.
3. **Logging:** A ticket is created in the ops dashboard with the guest name, property, timestamp, and message content. The caretaker gets a one-tap acknowledgement link.
4. **Fallback SLA:** A 30-minute timer starts. If the caretaker hasn't acknowledged the ticket, the system automatically escalates to the property manager via a second phone call. The guest is never left without a human in the loop.

---

### C. The Learning

Three complaints about the same issue at the same property is a systemic failure, not bad luck.

1. **Detection:** The `messages` table stores `query_type` and `property_id` on every inbound message. A scheduled job checks for recurring complaint patterns — if Villa B1 crosses a threshold for the same keyword cluster (e.g. "hot water", "geyser") within a rolling 60-day window, it raises a red flag on the ops dashboard.

2. **Action:** The system surfaces a suggested action to a human manager: block the next available unbooked day to send a plumber. I would not let the AI block the calendar automatically — that directly touches revenue and needs human sign-off. Once approved, the caretaker's mobile checklist is updated to require a photo of the working geyser as a mandatory step before the next check-in is cleared.
