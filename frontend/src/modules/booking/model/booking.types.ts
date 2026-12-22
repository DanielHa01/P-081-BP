/** Client view models. Replace/map wire DTOs when a backend contract is agreed. */
export type AddressField = "pickup" | "destination";

export interface PlaceCandidate {
  placeId: string;
  label: string;
}

export interface SelectedPlace extends PlaceCandidate {
  confirmed: boolean;
}

export interface FareQuote {
  quoteId: string;
  pickupPlaceId: string;
  destinationPlaceId: string;
  amountVnd: number;
  currency: "VND";
  expiresAt: string;
}

export interface BookingDraft {
  pickupQuery: string;
  destinationQuery: string;
  pickup: SelectedPlace | null;
  destination: SelectedPlace | null;
  quote: FareQuote | null;
  acceptedQuoteId: string | null;
}

export interface BookingReceipt {
  bookingId: string;
  status: "requested" | "confirmed";
}

export interface CreateBookingInput {
  pickupPlaceId: string;
  destinationPlaceId: string;
  quoteId: string;
  /** Reuse this key when reconciling/retrying the same explicit confirmation. */
  idempotencyKey: string;
}
