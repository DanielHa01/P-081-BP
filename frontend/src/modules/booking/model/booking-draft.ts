import type { AddressField, BookingDraft, FareQuote, PlaceCandidate } from "./booking.types";

export function createBookingDraft(): BookingDraft {
  return {
    pickupQuery: "",
    destinationQuery: "",
    pickup: null,
    destination: null,
    quote: null,
    acceptedQuoteId: null,
  };
}

/** Editing either address invalidates its candidate, the quote and confirmation. */
export function changeAddressQuery(
  draft: BookingDraft,
  field: AddressField,
  query: string,
): BookingDraft {
  return {
    ...draft,
    [field === "pickup" ? "pickupQuery" : "destinationQuery"]: query,
    [field]: null,
    quote: null,
    acceptedQuoteId: null,
  };
}

export function selectPlace(
  draft: BookingDraft,
  field: AddressField,
  candidate: PlaceCandidate,
): BookingDraft {
  return {
    ...draft,
    [field === "pickup" ? "pickupQuery" : "destinationQuery"]: candidate.label,
    [field]: { ...candidate, confirmed: false },
    quote: null,
    acceptedQuoteId: null,
  };
}

export function confirmPlace(draft: BookingDraft, field: AddressField): BookingDraft {
  const place = draft[field];
  if (!place) return draft;
  return { ...draft, [field]: { ...place, confirmed: true }, quote: null, acceptedQuoteId: null };
}

export function attachQuote(draft: BookingDraft, quote: FareQuote): BookingDraft {
  if (
    !draft.pickup?.confirmed ||
    !draft.destination?.confirmed ||
    quote.pickupPlaceId !== draft.pickup.placeId ||
    quote.destinationPlaceId !== draft.destination.placeId ||
    !Number.isSafeInteger(quote.amountVnd) ||
    quote.amountVnd < 0 ||
    !Number.isFinite(Date.parse(quote.expiresAt))
  ) {
    throw new Error("Báo giá không khớp địa chỉ đã xác nhận hoặc dữ liệu không hợp lệ.");
  }
  return { ...draft, quote, acceptedQuoteId: null };
}

export function acceptQuote(draft: BookingDraft, quoteId: string): BookingDraft {
  if (draft.quote?.quoteId !== quoteId) return draft;
  return { ...draft, acceptedQuoteId: quoteId };
}

/** UI eligibility only. The backend must repeat all checks and authorize ownership. */
export function canRequestBooking(draft: BookingDraft, now = Date.now()): boolean {
  const { pickup, destination, quote, acceptedQuoteId } = draft;
  return Boolean(
    pickup?.confirmed &&
      destination?.confirmed &&
      quote &&
      quote.pickupPlaceId === pickup.placeId &&
      quote.destinationPlaceId === destination.placeId &&
      acceptedQuoteId === quote.quoteId &&
      Number.isSafeInteger(quote.amountVnd) &&
      quote.amountVnd >= 0 &&
      Number.isFinite(now) &&
      Date.parse(quote.expiresAt) > now,
  );
}
