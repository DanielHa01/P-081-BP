export interface HandoffTicket {
  ticketId: string;
  callId: string;
  queueId: string;
  revision: number;
  state: "waiting" | "assigned" | "closed";
  ownerOperatorId: string | null;
  reason: string;
  summary: string;
}

export interface AcceptHandoffInput {
  ticketId: string;
  expectedRevision: number;
  idempotencyKey: string;
}
