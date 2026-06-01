import React, { createContext, useContext, useState, useCallback, useEffect } from "react";
import { getStream } from "@/lib/ws";

/**
 * TraceContext
 * ============
 * A tiny shared store of the most recent backend "trace".
 *
 * Source of traces:
 *   1. The component that performed the API call calls `playTrace(trace)`
 *      so we play it immediately (no race with the websocket).
 *   2. EVERY trace also arrives on the WebSocket stream — so the
 *      diagram animates even for requests issued by another tab or by
 *      a background poller. We de-duplicate by trace.id.
 */
const TraceContext = createContext(null);
export const useTrace = () => useContext(TraceContext);

export function TraceProvider({ children }) {
  const [trace, setTrace] = useState(null);

  const playTrace = useCallback((newTrace) => {
    if (!newTrace) return;
    setTrace({ ...newTrace, _ts: Date.now() });
  }, []);

  // subscribe to WS-pushed traces
  useEffect(() => {
    const stream = getStream();
    const off = stream.on("trace", (msg) => {
      if (!msg?.trace) return;
      setTrace((prev) => {
        if (prev && prev.id === msg.trace.id) return prev; // dedupe
        return { ...msg.trace, _ts: Date.now() };
      });
    });
    return () => off();
  }, []);

  return (
    <TraceContext.Provider value={{ trace, playTrace }}>
      {children}
    </TraceContext.Provider>
  );
}
