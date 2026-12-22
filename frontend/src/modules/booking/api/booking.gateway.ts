import { ApiUnavailableError } from "@/shared/api";
import type {
  BookingReceipt,
  CreateBookingInput,
  FareQuote,
  PlaceCandidate,
} from "../model/booking.types";

export interface BookingGateway {
  searchPlaces(query: string, signal?: AbortSignal): Promise<PlaceCandidate[]>;
  getQuote(
    input: { pickupPlaceId: string; destinationPlaceId: string },
    signal?: AbortSignal,
  ): Promise<FareQuote>;
  createBooking(input: CreateBookingInput, signal?: AbortSignal): Promise<BookingReceipt>;
}

/** No invented URLs: implement this adapter only after agreeing the backend contract. */
export const unavailableBookingGateway: BookingGateway = {
  async searchPlaces() {
    throw new ApiUnavailableError("Chưa tích hợp API xác nhận địa chỉ.");
  },
  async getQuote() {
    throw new ApiUnavailableError("Chưa tích hợp API báo giá.");
  },
  async createBooking() {
    throw new ApiUnavailableError("Chưa tích hợp API tạo booking.");
  },
};
