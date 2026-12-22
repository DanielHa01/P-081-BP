/** Frontend view model; ownership is authorized by the backend, never by this type. */
export interface TripSummary {
  tripId: string;
  pickupLabel: string;
  destinationLabel: string;
  status: "pending" | "confirmed" | "driver_arriving" | "in_progress" | "completed" | "cancelled";
}
