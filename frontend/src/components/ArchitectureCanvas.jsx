import React, { useEffect, useMemo, useRef, useState } from "react";
import api from "@/lib/api";
import { useTrace } from "@/context/TraceContext";

/**
 * ArchitectureCanvas
 * ==================
 * SVG diagram of the simulated microservice topology.
 * When a `trace` arrives via TraceContext, it spawns animated packets
 * along the edges that the trace touched (in order).
 */


const NODE_COLORS = {
  external:  "#FFFFFF",
  gateway:   "#0D47A1",
  service:   "#198754",
  infra:     "#6C757D",
};

// service-name -> diagram node id (the gateway uses these names in spans)
const SERVICE_TO_NODE = {
  api_gateway: "api_gateway",
  auth: "auth",
  accounts: "accounts",
  transactions: "transactions",
  ledger: "ledger",
  fraud: "fraud",
  notifications: "notifications",
  cache: "cache",
  db: "db",
  queue: "queue",
};

export default function ArchitectureCanvas() {
  const [topology, setTopology] = useState(null);
  const [packets, setPackets] = useState([]);
  const [serviceStates, setServiceStates] = useState({}); // name -> {status, breaker}
  const { trace } = useTrace();
  const containerRef = useRef(null);

  // ----- load topology + service health (polling) -----
  useEffect(() => {
    let alive = true;
    api.get("/system/architecture").then((r) => alive && setTopology(r.data));

    const pollHealth = async () => {
      try {
        const r = await api.get("/system/services");
        if (!alive) return;
        const map = {};
        r.data.services.forEach((s) => {
          map[s.service] = s;
        });
        setServiceStates(map);
      } catch { /* ignored */ }
    };
    pollHealth();
    const id = setInterval(pollHealth, 4000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  // ----- spawn packets when a new trace arrives -----
  useEffect(() => {
    if (!trace || !topology) return;
    const hops = ["client", ...trace.spans.map((s) => SERVICE_TO_NODE[s.service] || s.service)];
    const sequence = [];
    for (let i = 0; i < hops.length - 1; i++) {
      const from = hops[i];
      const to = hops[i + 1];
      if (!from || !to || from === to) continue;
      sequence.push({ from, to, status: trace.spans[i]?.status || "ok" });
    }

    sequence.forEach((hop, idx) => {
      setTimeout(() => {
        const pkt = { ...hop, id: `${trace.id}-${idx}-${Date.now()}` };
        setPackets((prev) => [...prev, pkt]);
        // remove after animation completes
        setTimeout(() => {
          setPackets((prev) => prev.filter((p) => p.id !== pkt.id));
        }, 1300);
      }, idx * 600);
    });
  }, [trace, topology]);

  const nodeById = useMemo(() => {
    if (!topology) return {};
    const m = {};
    topology.nodes.forEach((n) => { m[n.id] = n; });
    return m;
  }, [topology]);

  if (!topology) {
    return (
      <div className="border-2 border-black bg-white h-[600px] flex items-center justify-center font-mono text-sm">
        Loading topology…
      </div>
    );
  }

  // Coordinates are expressed in percent of canvas (0..100). The SVG
  // uses preserveAspectRatio="none" so percent maps to actual px.
  return (
    <div
      ref={containerRef}
      className="relative w-full h-[600px] border-2 border-black bg-white overflow-hidden"
      data-testid="architecture-canvas"
      style={{
        backgroundImage:
          "linear-gradient(rgba(0,0,0,0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(0,0,0,0.05) 1px, transparent 1px)",
        backgroundSize: "24px 24px",
      }}
    >
      {/* edges */}
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="absolute inset-0 w-full h-full"
      >
        {topology.edges.map(([a, b], idx) => {
          const na = nodeById[a]; const nb = nodeById[b];
          if (!na || !nb) return null;
          return (
            <line
              key={idx}
              x1={na.x} y1={na.y} x2={nb.x} y2={nb.y}
              stroke="#9CA3AF"
              strokeWidth={0.25}
              strokeDasharray="0.8 0.6"
              vectorEffect="non-scaling-stroke"
            />
          );
        })}
      </svg>

      {/* animated packets */}
      {packets.map((p) => {
        const a = nodeById[p.from]; const b = nodeById[p.to];
        if (!a || !b) return null;
        const color = p.status === "rejected" || p.status === "down"
          ? "#DC3545"
          : p.status === "compensated"
          ? "#FFC107"
          : "#0D47A1";
        return (
          <span
            key={p.id}
            data-testid="trace-packet"
            className="absolute z-30 rounded-full"
            style={{
              left: `${a.x}%`, top: `${a.y}%`,
              width: 10, height: 10, marginLeft: -5, marginTop: -5,
              background: color, boxShadow: `0 0 10px ${color}`,
              animation: `pkt-${p.id} 1.2s linear forwards`,
            }}
          >
            <style>{`
              @keyframes pkt-${p.id} {
                0%   { left: ${a.x}%; top: ${a.y}%; opacity: 0; }
                10%  { opacity: 1; }
                90%  { opacity: 1; }
                100% { left: ${b.x}%; top: ${b.y}%; opacity: 0; }
              }
            `}</style>
          </span>
        );
      })}

      {/* nodes */}
      {topology.nodes.map((n) => {
        const svc = serviceStates[n.id];
        const status = svc?.status || "up";
        const breaker = svc?.breaker?.state |
         "closed";
        const isDown = status === "down" || breaker === "open";
        const isDegraded = status === "degraded" || breaker === "half_open";

        const borderColor = isDown ? "#DC3545" : isDegraded ? "#FFC107" : "#000";
        const bg = n.kind === "gateway" ? "#0D47A1" : "#FFFFFF";
        const fg = n.kind === "gateway" ? "#FFFFFF" : "#121212";

        return (
          <div
            key={n.id}
            data-testid={`diagram-node-${n.id}`}
            className="absolute z-20 -translate-x-1/2 -translate-y-1/2 px-2.5 py-1.5 font-mono text-[11px] font-semibold uppercase tracking-wider"
            style={{
              left: `${n.x}%`, top: `${n.y}%`,
              backgroundColor: bg, color: fg,
              border: `2px solid ${borderColor}`,
              boxShadow: "3px 3px 0px rgba(0,0,0,1)",
              minWidth: 100, textAlign: "center",
            }}
          >
            <div>{n.label}</div>
            {svc?.telemetry ? (
              <div className="text-[9px] font-normal mt-0.5 normal-case text-gray-500">
                {svc.telemetry.requests} req · {svc.telemetry.avg_latency_ms}ms
              </div>
            ) : null}
            {isDown ? (
              <div className="text-[9px] font-bold mt-0.5 text-red-600">DOWN</div>
            ) : isDegraded ? (
              <div className="text-[9px] font-bold mt-0.5 text-yellow-600">DEGRADED</div>
            ) : null}
          </div>
        );
      })}

      {/* legend */}
      <div className="absolute bottom-2 left-2 bg-white border border-black px-2 py-1 font-mono text-[10px] z-40">
        <div><span className="inline-block w-2 h-2 bg-[#0D47A1] mr-1" /> packet</div>
        <div><span className="inline-block w-2 h-2 bg-[#FFC107] mr-1" /> degraded</div>
        <div><span className="inline-block w-2 h-2 bg-[#DC3545] mr-1" /> down/error</div>
      </div>
    </div>
  );
}


// https://chatgpt.com/c/6a351ae1-69e4-83ee-ab4c-f79cd546db2b

//find out how it actually looks like using some ai or aopen up some ai website
// 02770500-344e-494d-9b56-b72d79aa50ad 


// https://chatgpt.com/c/6a1af533-eb44-83aa-b9a9-1b0ab4060126 

// {
//   "nodes": [
//     {"id":"client"},
//     {"id":"api_gateway"},
//     {"id":"transactions"},
//     {"id":"ledger"}
//   ],

//   "edges":[
//     ["client","api_gateway"],
//     ["api_gateway","transactions"],
//     ["transactions","ledger"]
//   ]
// }


// amazing explanation pattern 
// https://claude.ai/chat/ea2c8fb5-70f5-4738-89d7-9350552b2bac