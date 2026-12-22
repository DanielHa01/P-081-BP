import { ApiUnavailableError } from "@/shared/api";
import type { AcceptHandoffInput, HandoffTicket } from "../model/handoff.types";

export interface HandoffGateway {
  listAssignedQueue(signal?: AbortSignal): Promise<HandoffTicket[]>;
  getAuthorizedContext(ticketId: string, signal?: AbortSignal): Promise<HandoffTicket>;
  /** Backend derives the operator identity from the session and locks ownership atomically. */
  accept(input: AcceptHandoffInput, signal?: AbortSignal): Promise<HandoffTicket>;
}

export const unavailableHandoffGateway: HandoffGateway = {
  async listAssignedQueue() {
    throw new ApiUnavailableError("Chưa tích hợp API hàng chờ tổng đài viên.");
  },
  async getAuthorizedContext() {
    throw new ApiUnavailableError("Chưa tích hợp API ngữ cảnh cuộc gọi được phân công.");
  },
  async accept() {
    throw new ApiUnavailableError("Chưa tích hợp API nhận bàn giao cuộc gọi.");
  },
};
