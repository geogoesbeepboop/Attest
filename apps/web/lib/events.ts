// The SSE reducer skeleton — the "reducer over a live feed" spine (IDEATION §6).
// Envelope shape is typed from the generated contract (@attest/contracts),
// which the drift gate keeps in lockstep with the FastAPI app.

import type { components } from "@attest/contracts";

export type Envelope = components["schemas"]["Envelope"];

export type FeedState = {
  connected: boolean;
  schemaVersion: string | null;
  eventCount: number;
  lastHeartbeatTs: string | null;
  eventsByAgent: Record<string, number>;
  lastError: string | null;
};

export const initialFeedState: FeedState = {
  connected: false,
  schemaVersion: null,
  eventCount: 0,
  lastHeartbeatTs: null,
  eventsByAgent: {},
  lastError: null,
};

export type FeedAction =
  | { kind: "connected" }
  | { kind: "disconnected"; error: string }
  | { kind: "envelope"; envelope: Envelope };

export function feedReducer(state: FeedState, action: FeedAction): FeedState {
  switch (action.kind) {
    case "connected":
      return { ...state, connected: true, lastError: null };
    case "disconnected":
      return { ...state, connected: false, lastError: action.error };
    case "envelope": {
      const env = action.envelope;
      const next: FeedState = {
        ...state,
        eventCount: state.eventCount + 1,
        schemaVersion: env.schema_version ?? state.schemaVersion,
      };
      if (env.type === "heartbeat") {
        next.lastHeartbeatTs = env.ts ?? null;
      }
      if (env.agent) {
        next.eventsByAgent = {
          ...state.eventsByAgent,
          [env.agent]: (state.eventsByAgent[env.agent] ?? 0) + 1,
        };
      }
      return next;
    }
  }
}
