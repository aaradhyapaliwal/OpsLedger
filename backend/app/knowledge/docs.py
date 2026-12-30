"""Operational knowledge base.

10+ realistic policy documents. Each document has a doc_id, version, effective date,
and one or more sections. Two rules genuinely conflict (refund window: POL-100 30 days
vs POL-400 45 days for Gold/Enterprise, and POL-300 90 days for defective), and one
dated addendum (POL-101, effective 2025-06-01) partially supersedes POL-100's
Refund Eligibility section by adding a restocking fee after 14 days.
"""
from datetime import date

# Each doc: doc_id, title, version, effective_date, supersedes (optional), precedence,
# sections: list of {section, content}
DOCS = [
    {
        "doc_id": "POL-100", "title": "Refund Policy", "version": "1.3",
        "effective_date": date(2025, 1, 1), "precedence": 10, "supersedes": "",
        "sections": [
            {"section": "Refund Eligibility", "content":
             "Customers may request a refund within 30 days of purchase for items in new, used, or defective condition. "
             "Refunds are issued to the original payment method within 5-7 business days of approval. "
             "This section is partially superseded by POL-101 (Refund Policy Addendum, effective 2025-06-01) regarding restocking fees."},
            {"section": "Refund Method", "content":
             "Approved refunds are returned to the original payment method. Store credit may be offered for discretionary refunds."},
        ],
    },
    {
        "doc_id": "POL-101", "title": "Refund Policy Addendum", "version": "1.0",
        "effective_date": date(2025, 6, 1), "precedence": 20, "supersedes": "POL-100",
        "sections": [
            {"section": "Restocking Fee", "content":
             "Effective 2025-06-01, a 20% restocking fee applies to refunds requested more than 14 days after purchase. "
             "The restocking fee is waived if the item is defective or the customer is Enterprise tier. "
             "This addendum partially supersedes POL-100 §Refund Eligibility."},
        ],
    },
    {
        "doc_id": "POL-200", "title": "Shipping and Delivery SLA", "version": "1.4",
        "effective_date": date(2025, 1, 15), "precedence": 15, "supersedes": "",
        "sections": [
            {"section": "Delivery Windows", "content":
             "Standard shipping delivers within 5-7 business days. Express shipping delivers within 2-3 business days. "
             "Orders shipped to remote regions may take an additional 3 business days."},
            {"section": "Late Delivery", "content":
             "If a shipment is more than 3 business days late past its SLA window, the customer is eligible for a full "
             "shipping refund and may request order cancellation before delivery."},
        ],
    },
    {
        "doc_id": "POL-300", "title": "Product Warranty Policy", "version": "2.0",
        "effective_date": date(2025, 3, 1), "precedence": 30, "supersedes": "",
        "sections": [
            {"section": "Defective Item Returns", "content":
             "Defective items may be returned within 90 days of delivery for a full refund with no restocking fee. "
             "Defective items are exempt from the standard 30-day refund window."},
            {"section": "Warranty Exclusions", "content":
             "Physical damage caused by misuse, liquid damage, and unauthorized modifications are excluded from warranty coverage."},
        ],
    },
    {
        "doc_id": "POL-400", "title": "Account Tier Rules", "version": "1.1",
        "effective_date": date(2025, 2, 15), "precedence": 25, "supersedes": "",
        "sections": [
            {"section": "Extended Return Window", "content":
             "Gold and Enterprise tier customers receive an extended 45-day return window. "
             "Silver tier receives the standard 30-day window. Enterprise tier customers are also exempt from restocking fees."},
            {"section": "Tier Benefits", "content":
             "Enterprise tier includes priority support and a 45-day return window. Gold tier includes a 45-day window. "
             "Silver tier includes standard 30-day returns."},
        ],
    },
    {
        "doc_id": "POL-500", "title": "Regional Exceptions", "version": "1.2",
        "effective_date": date(2025, 4, 10), "precedence": 35, "supersedes": "",
        "sections": [
            {"section": "EU UK Consumer Rights", "content":
             "Customers in the EU and UK have a statutory 14-day right of withdrawal from the date of delivery. "
             "Shipping costs are non-refundable under statutory withdrawal except for defective goods."},
            {"section": "Regional Restrictions", "content":
             "Some electronics and hazardous goods cannot be shipped to restricted regions. Such orders are cancelled with a full refund."},
        ],
    },
    {
        "doc_id": "POL-600", "title": "Cancellation Policy", "version": "1.0",
        "effective_date": date(2025, 1, 5), "precedence": 12, "supersedes": "",
        "sections": [
            {"section": "Pre-shipment Cancellation", "content":
             "Orders may be cancelled for a full refund at any time before the shipment status changes to 'shipped'. "
             "Once shipped, the return process applies instead."},
            {"section": "Post-shipment Cancellation", "content":
             "After shipment, cancellation is only possible via a return request subject to the Return and Restocking Policy."},
        ],
    },
    {
        "doc_id": "POL-700", "title": "Return and Restocking Policy", "version": "2.1",
        "effective_date": date(2025, 5, 20), "precedence": 18, "supersedes": "",
        "sections": [
            {"section": "Restocking Rules", "content":
             "Opened or used items returned outside the defective workflow are subject to a 15% restocking fee, "
             "and the refund is calculated at 90% of the order amount. Return shipping is the customer's responsibility."},
            {"section": "Non Returnable Items", "content":
             "Gift cards, personalized items, and opened software licenses are non-returnable."},
        ],
    },
    {
        "doc_id": "POL-800", "title": "Payment Dispute Policy", "version": "1.0",
        "effective_date": date(2025, 2, 1), "precedence": 14, "supersedes": "",
        "sections": [
            {"section": "Chargeback Handling", "content":
             "Customers who initiate a bank chargeback are not eligible for a direct refund through OpsLedger. "
             "The dispute must be resolved with the payment processor before any refund can be issued."},
            {"section": "Duplicate Charges", "content":
             "Verified duplicate charges are refunded in full within 3 business days."},
        ],
    },
    {
        "doc_id": "POL-900", "title": "Customer Support Escalation Policy", "version": "1.1",
        "effective_date": date(2025, 3, 20), "precedence": 40, "supersedes": "",
        "sections": [
            {"section": "Escalation Criteria", "content":
             "Escalate to a human support agent when: the request is not covered by any policy; the order cannot be found; "
             "the customer disputes a policy decision; or the refund amount exceeds $500. "
             "Agents must never invent policy details when the answer cannot be established from the knowledge base."},
        ],
    },
    {
        "doc_id": "POL-950", "title": "Fraud Escalation Policy", "version": "1.0",
        "effective_date": date(2025, 4, 1), "precedence": 50, "supersedes": "",
        "sections": [
            {"section": "Suspicious Activity", "content":
             "Orders flagged for fraud, chargeback, or dispute activity are escalated to the fraud team. "
             "No refund may be issued while a fraud flag is active. The agent must not process refunds on flagged accounts."},
        ],
    },
]
