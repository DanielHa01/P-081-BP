import { describe, it } from 'vitest';
import { expectSchema as validate } from '@/shared/testing/openapi';
import { createDemoRideGateway } from './demo-ride.gateway';

describe('demo payloads against the canonical OpenAPI schemas', () => {
  it('conforms throughout route, quote, confirmation and booking', async () => {
    const gateway = createDemoRideGateway();
    const key = () => crypto.randomUUID();
    const call = await gateway.createCall(key()); validate('CallSession', call);
    const callId = String(call.call_session_id);
    const pickup = await gateway.searchAddress(callId, 'PICKUP', 'A1', 0, key()); validate('CandidateSearchResult', pickup);
    const dropoff = await gateway.searchAddress(callId, 'DROPOFF', 'B2', 1, key()); validate('CandidateSearchResult', dropoff);
    const first = (pickup.candidates as Array<{ candidate_id: string }>)[0];
    const second = (dropoff.candidates as Array<{ candidate_id: string }>)[0];
    validate('CallSession', await gateway.confirmRoute(callId, first.candidate_id, second.candidate_id, 2, key()));
    const quote = await gateway.createQuote(callId, 3, key()); validate('Quote', quote);
    validate('Quote', await gateway.getQuote(String(quote.quote_id)));
    const optionId = (quote.options as Array<{ option_id: string }>)[0].option_id;
    const confirmation = await gateway.createConfirmation(callId, String(quote.quote_id), optionId, 3, key()); validate('Confirmation', confirmation);
    const confirmationId = String(confirmation.confirmation_request_id);
    validate('Confirmation', await gateway.getConfirmation(confirmationId));
    validate('PresentationReceipt', await gateway.recordPresentation(confirmationId, String(confirmation.summary_hash), 3, key()));
    validate('Booking', await gateway.createBooking(confirmationId, 3));
    validate('Operation', await gateway.getOperation(confirmationId, 'CREATE_BOOKING'));
    const list = await gateway.listBookings(); validate('BookingList', list);
    const bookingId = String((list.items as Array<{ booking_id: string }>)[0].booking_id);
    validate('Booking', await gateway.getBooking(bookingId));
    validate('CallSession', await gateway.getCall(callId));
    validate('EventPage', await gateway.listEvents(callId, 0));
    const newCall = await gateway.createCall(key());
    validate('CallSession', await gateway.rebook(bookingId, String(newCall.call_session_id), 0, key()));
    validate('CallSession', await gateway.endCall(callId, 'CUSTOMER_ENDED', key()));
  });
});
