// https://chatgpt.com/c/6a2a5acf-fea4-83aa-887a-96ee93f0bcbc
import React, { useEffect, useRef, useState } from "react";
import api from "@/lib/api";
import { getStream } from "@/lib/ws";
// https://claude.ai/chat/d7213fe2-570e-4997-9332-d8a1612d69d4
export default function EventLog() {
  const [events, setEvents] = useState([]);
  const [connected, setConnected] = useState(false);
  const ref = useRef(null);

  // bootstrap from REST
  useEffect(() => {
    let alive = true;
    api.get("/system/events", { params: { limit: 60 } })
      .then((r) => { if (alive) setEvents(r.data.events); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  // live updates via WS
  useEffect(() => {
    const stream = getStream();
    const offEvent = stream.on("event", (msg) => {
      if (!msg?.data) return;
      setEvents((prev) => [msg.data, ...prev].slice(0, 100));
    });
    const offSnap = stream.on("snapshot", (msg) => {
      if (msg.events?.length) setEvents(msg.events);
    });
    const offOpen = stream.on("__open__",  () => setConnected(true));
    const offClose = stream.on("__close__", () => setConnected(false));
    return () => { offEvent(); offSnap(); offOpen(); offClose(); };
  }, []);

  return (
    <div className="border-2 border-black bg-white">
      <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest flex items-center justify-between">
        <span>Event Bus — live stream</span>
        <span className="flex items-center gap-2 font-mono text-[10px]">
          <span
            data-testid="ws-status"
            className={`inline-block w-2 h-2 rounded-full ${connected ? "bg-green-500" : "bg-gray-400"}`}
          />
          <span className="text-gray-500">{connected ? "WS LIVE" : "WS RECONNECT…"}</span>
          <span className="text-gray-500">{events.length} evts</span>
        </span>
      </div>
      <div
        ref={ref}
        className="h-72 overflow-y-auto bg-black text-green-400 p-3 font-mono text-[11px] leading-relaxed"
        data-testid="event-log"
      >
        {events.length === 0 && (
          <div className="text-gray-500">// waiting for events…</div>
        )}
        {events.map((e, i) => (
          <div key={`${e.ts}-${i}`} data-testid="event-log-entry" className="mb-0.5">
            <span className="text-gray-500">[{e.ts.split("T")[1]?.slice(0, 8)}]</span>{" "}
            <span className="text-yellow-300">{e.topic}</span>{" "}
            <span className="text-green-400">{JSON.stringify(e.payload)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

