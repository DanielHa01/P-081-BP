import { ApiUnavailableError } from "@/shared/api";
import type { TripSummary } from "../model/trips.types";

export interface TripsGateway {
  listOwnTrips(signal?: AbortSignal): Promise<TripSummary[]>;
  getOwnTrip(tripId: string, signal?: AbortSignal): Promise<TripSummary>;
}

export const unavailableTripsGateway: TripsGateway = {
  async listOwnTrips() {
    throw new ApiUnavailableError("Chưa tích hợp API danh sách chuyến của khách hàng.");
  },
  async getOwnTrip() {
    throw new ApiUnavailableError("Chưa tích hợp API tra cứu chuyến.");
  },
};
