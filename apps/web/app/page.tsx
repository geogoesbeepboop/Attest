"use client";

// Walking-skeleton page: proves the two seams the groundwork exists to prove —
// (1) typed fetches through the generated contract, (2) the SSE feed folding
// into state through a reducer. Product surfaces replace this in Phase 1.

import { useEffect, useReducer, useState } from "react";
import type { components } from "@attest/contracts";
import { feedReducer, initialFeedState } from "@/lib/events";

type Health = components["schemas"]["Health"];
type CloseStatus = components["schemas"]["CloseStatus"];

export default function Home() {
  const [health, setHealth] = useState<Health | null>(null);
  const [close, setClose] = useState<CloseStatus | null>(null);
  const [feed, dispatch] = useReducer(feedReducer, initialFeedState);

  useEffect(() => {
    fetch("/api/attest/healthz")
      .then((r) => r.json() as Promise<Health>)
      .then(setHealth)
      .catch(() => setHealth(null));
    fetch("/api/attest/v1/close/status")
      .then((r) => r.json() as Promise<CloseStatus>)
      .then(setClose)
      .catch(() => setClose(null));

    const es = new EventSource("/api/attest/v1/events/stream");
    es.onopen = () => dispatch({ kind: "connected" });
    es.onerror = () => dispatch({ kind: "disconnected", error: "stream error" });
    const onAny = (e: MessageEvent) =>
      dispatch({ kind: "envelope", envelope: JSON.parse(e.data as string) });
    // sse-starlette publishes named events; heartbeat is the skeleton's proof.
    es.addEventListener("heartbeat", onAny);
    return () => es.close();
  }, []);

  return (
    <main>
      <h1>Attest — walking skeleton</h1>
      <section>
        <h2>API (typed via @attest/contracts)</h2>
        <pre>{health ? JSON.stringify(health, null, 2) : "api unreachable"}</pre>
        <pre>{close ? JSON.stringify(close, null, 2) : ""}</pre>
      </section>
      <section>
        <h2>Event feed (SSE → reducer)</h2>
        <pre>
          {JSON.stringify(
            {
              connected: feed.connected,
              schemaVersion: feed.schemaVersion,
              eventCount: feed.eventCount,
              lastHeartbeatTs: feed.lastHeartbeatTs,
            },
            null,
            2,
          )}
        </pre>
      </section>
    </main>
  );
}
