import requests
import time

URL = "http://localhost:8000/webhook/message"

tests = [
    {
        "name": "Pre-sales: Availability + pricing",
        "payload": {
            "source": "whatsapp",
            "guest_name": "Rahul",
            "booking_ref": "B1",
            "property_id": "villa-b1",
            "timestamp": "2026-05-05T10:30:00Z",
            "message": "Is the villa available from April 20 to 24? What is the rate for 2 adults?",
        },
    },
    {
        "name": "Post-sales: Check-in + special request",
        "payload": {
            "source": "airbnb",
            "guest_name": "Priya",
            "booking_ref": "B2",
            "property_id": "villa-b1",
            "timestamp": "2026-05-06T14:45:00Z",
            "message": "We are arriving tomorrow. Can we get an airport transfer?",
        },
    },
    {
        "name": "Complaint: 3am emergency",
        "payload": {
            "source": "direct",
            "guest_name": "Vikram",
            "booking_ref": "B3",
            "property_id": "villa-b1",
            "timestamp": "2026-05-07T03:15:00Z",
            "message": "The AC is broken and we are freezing. This is unacceptable.",
        },
    },
    {
        "name": "Low confidence: Out-of-context question",
        "payload": {
            "source": "instagram",
            "guest_name": "Ananya",
            "booking_ref": "B4",
            "property_id": "villa-b1",
            "timestamp": "2026-05-08T11:00:00Z",
            "message": "Do you allow pets? Is there parking for two cars nearby?",
        },
    },
]

print("=" * 60)
print("Nistula Webhook — Test Suite")
print("=" * 60)

for t in tests:
    print(f"\n[TEST] {t['name']}")
    try:
        res = requests.post(URL, json=t["payload"], timeout=30)
        res.raise_for_status()
        data = res.json()
        print(f"  action         : {data['action']}")
        print(f"  query_type     : {data['query_type']}")
        print(f"  confidence     : {data['confidence_score']}")
        print(f"  drafted_reply  : {data['drafted_reply'][:120]}...")
    except requests.exceptions.HTTPError as e:
        print(f"  HTTP Error     : {e.response.status_code} — {e.response.text}")
    except Exception as e:
        print(f"  Error          : {e}")
    time.sleep(1)

print("\n" + "=" * 60)
print("Done.")
print("=" * 60)
