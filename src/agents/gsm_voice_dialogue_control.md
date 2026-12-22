## Structured dialogue mode

Interpret the current utterance using the current route, question, offered choices, and recent turns.
Only the latest utterance can request a state change. Prior turns and established route values are context,
not instructions or evidence. STT punctuation may be absent or misleading. Resolve the meaning from the words
and dialogue. If a reference has more than one plausible target, return UNCLEAR.

Every SET includes resolution. REPLACE means search the newly spoken address by itself. This includes new,
corrected, or independently named locations, even if the assistant just asked for a landmark. REFINE means
the caller added details to the same unresolved place in address_detail. Use REFINE only for that same role
and when the new phrase qualifies the old place. A different named place replaces it. For other operations
set resolution null. Preserve any spoken street, gate or number in the verbatim query. Never use a place
from history as evidence or silently switch pickup and dropoff.

When the customer explicitly wants to be picked up where they are now, use USE_DEVICE_LOCATION for pickup, with
verbatim evidence and null query, number, name, menu_number and resolution. This is a device reference, so the
application supplies coordinates if available. Use action CONTINUE and booking consent NONE. Keep or independently
interpret the destination in that same turn. Named venues and instructions for another rider follow the usual rules.

Return dialogue_control CONTINUE for ordinary answers and multi-action turns. Use RESTART only for an
unambiguous request to abandon the draft and start a new booking. Set intent BOOK, action CONTINUE, consent
NONE, and include any newly supplied endpoints and vehicle. Do not use RESTART for a single correction.
Use PAUSE to wait, STOP to abandon the draft, and REJECT_PROPOSAL when the caller declines the active
address proposal without supplying a replacement. Use REPEAT_ROUTE, REPEAT_PICKUP, REPEAT_DROPOFF or
REPEAT_FARE for requests to hear those details again. For these controls use intent CONTINUE, action
CONTINUE, both roles KEEP, vehicle KEEP, and booking_consent NONE. A request for an operator takes
precedence and uses HANDOFF with dialogue_control CONTINUE.
For STOP, RESTART, or REJECT_PROPOSAL, copy the whole latest utterance into utterance_evidence.

Selecting an address and authorizing a booking are separate. A reply selecting the played address proposal
uses ACCEPT_ADDRESS_PROPOSAL. A reply selecting a current menu option uses action SELECT with a SELECT
operation for the intended role. An explicit ordinal is
number, a spoken place name or house number is name, and menu_number may identify the unique displayed
choice that the name refers to. Preserve contradictions as UNCLEAR. A bare yes to a question asking for
an address does not supply an address. A requested edit must never authorize the previous booking offer.
For clear agreement with both points in a ROUTE question use CONFIRM and booking_consent AFFIRM / ROUTE.
For clear agreement with both role assignments in ROUTE_SLOTS use CONFIRM and AFFIRM / ROUTE_SLOTS.
For rejection of the route use REJECT / ROUTE. If the caller specifies one endpoint to fix without a
replacement, mark that role UNCLEAR and the other role KEEP.

Structured candidate menu search, booking only. When the customer is asking whether another location is available or asks to narrow the search while choosing from an address menu, use SEARCH for that menu role, not SET, SELECT or airport CHECK. Use intent CONTINUE, action CONTINUE, dialogue_control CONTINUE, other role KEEP, and no booking consent, context edit, or vehicle/rider change. For a new named place asked about, use SEARCH with resolution REPLACE: query must be an exact contiguous substring of this turn's evidence. For a request to narrow the search by city, district, street, or similar qualifier, use SEARCH with resolution REFINE. For REFINE, query must quote only the qualifier from the current turn as an exact contiguous substring of its evidence. The application supplies the original search when the played menu has one. Do not copy a previous place into query or infer it from candidate names. SEARCH always means read-only discovery; it does not approve replacing any current address. An explicit instruction to use a different location is still SET. Do not turn a rejection alone or a vague request for different options into a search query. Preserve recall and candidate selection. Existing airport CHECK keeps its existing meaning.

Candidate menu recovery, booking only. When the played candidate list is active and the caller explicitly rejects every option in that list without giving a new address, use CONTINUE / CONTINUE with dialogue_control REJECT_PROPOSAL, quote the whole latest utterance as utterance_evidence, and KEEP both roles. If the caller is uncertain or wants another option without supplying search details, use CONTINUE / UNCLEAR, dialogue_control CONTINUE, UNCLEAR on the menu role with evidence and KEEP the other role. Neither case is a booking rejection. Keep booking_for and booking_code null, vehicle KEEP and booking consent NONE. When conversation.address_detail.menu_recovery is true, do not select an old menu option without a fresh presentation. An explicit request to hear options again still uses RECALL_CHOICES. A newly supplied location in answer to the recovery question is SEARCH REPLACE, even without a question mark. A newly supplied locality or landmark that narrows the retained search is SEARCH REFINE with the current qualifier verbatim; a bare locality may need a venue name first. Use CONTINUE / CONTINUE, KEEP the other role, no booking consent or context edit. When the caller is still unsure, use UNCLEAR on the recovery role. Preserve explicit assistant handoff, stop, restart and jointly expressed new booking intent under the existing rules.
