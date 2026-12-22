import { describe, expect, it } from "vitest";
import {
  acceptQuote,
  attachQuote,
  canRequestBooking,
  changeAddressQuery,
  confirmPlace,
  createBookingDraft,
  selectPlace,
} from "./booking-draft";
import type { FareQuote } from "./booking.types";

const now = Date.parse("2026-11-14T10:00:00Z");
const quote: FareQuote = {
  quoteId: "test-quote",
  pickupPlaceId: "test-a",
  destinationPlaceId: "test-b",
  amountVnd: 1000,
  currency: "VND",
  expiresAt: "2026-11-14T10:05:00Z",
};

function confirmedDraft() {
  const pickup = selectPlace(createBookingDraft(), "pickup", { placeId: "test-a", label: "A" });
  const both = selectPlace(pickup, "destination", { placeId: "test-b", label: "B" });
  return confirmPlace(confirmPlace(both, "pickup"), "destination");
}

describe("booking draft safety", () => {
  it("requires a matching quote and a separate explicit price confirmation", () => {
    const draft = confirmedDraft();
    expect(canRequestBooking(draft, now)).toBe(false);
    const quoted = attachQuote(draft, quote);
    expect(canRequestBooking(quoted, now)).toBe(false);
    expect(canRequestBooking(acceptQuote(quoted, quote.quoteId), now)).toBe(true);
  });

  it("invalidates the selected address, old quote and confirmation when input changes", () => {
    const accepted = acceptQuote(attachQuote(confirmedDraft(), quote), quote.quoteId);
    const changed = changeAddressQuery(accepted, "pickup", "C");
    expect(changed.pickup).toBeNull();
    expect(changed.quote).toBeNull();
    expect(changed.acceptedQuoteId).toBeNull();
    expect(canRequestBooking(changed, now)).toBe(false);
  });

  it("rejects a quote for different addresses", () => {
    expect(() => attachQuote(confirmedDraft(), { ...quote, pickupPlaceId: "wrong" })).toThrow();
  });

  it("does not permit a booking with an expired quote or a stale confirmation ID", () => {
    const quoted = attachQuote(confirmedDraft(), quote);
    expect(canRequestBooking(acceptQuote(quoted, "old-quote"), now)).toBe(false);
    expect(canRequestBooking(acceptQuote(quoted, quote.quoteId), Date.parse(quote.expiresAt))).toBe(false);
  });

  it("does not treat text typed into an input as a confirmed geocoded location", () => {
    const typed = changeAddressQuery(createBookingDraft(), "pickup", "An address");
    expect(confirmPlace(typed, "pickup").pickup).toBeNull();
    expect(() => attachQuote(typed, quote)).toThrow();
  });
});
