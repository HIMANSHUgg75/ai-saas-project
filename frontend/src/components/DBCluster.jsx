// continously repeat this code number of times
// https://chatgpt.com/c/6a26bcf8-7834-8321-bb1b-45ca6e9dd2ba
// main file explanation and live demo  ,data flow 
// https://claude.ai/chat/701aaef5-a8eb-4a52-8fc2-1267979ff22e
// https://chatgpt.com/c/6a283a6e-aa8c-8321-847b-8aca8d550f57. 

import React, { useEffect, useState } from "react";
import api from "@/lib/api";
import { getStream } from "@/lib/ws";

/**
 * DBCluster
 * =========
 * Live MongoDB cluster visualisation. 3 shards × (1 primary + 2 replicas).
 * - shows per-node read/write counters
 * - pulses the node that received the most recent op (via WS push)
 * - shows the last 8 routing decisions as a log
 */
export default function DBCluster() {
  const [snap, setSnap] = useState(null);
  const [pulses, setPulses] = useState({}); // node-id -> timestamp
  const [recent, setRecent] = useState([]);


  // bootstrap state from REST
  useEffect(() => {
    let alive = true;
    api.get("/system/db_cluster").then((r) => {
      if (alive) {
        setSnap(r.data);
        setRecent(r.data.recent_ops || []);
      }
    }).catch(() => {});
    const id = setInterval(async () => {
      try {
        const r = await api.get("/system/db_cluster");
        if (alive) setSnap(r.data);
      } catch { /* */ }
    }, 4000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  // live updates over WS
  useEffect(() => {
    const stream = getStream();
    const off = stream.on("db", (msg) => {
      const op = msg.data;
      setPulses((p) => ({ ...p, [op.node]: Date.now() }));
      setRecent((r) => [op, ...r].slice(0, 30));
      // bump counters locally between REST polls
      setSnap((s) => {
        if (!s) return s;
        const shards = s.shards.map((sh) => {
          if (sh.shard !== op.shard) return sh;
          const bump = (n) => n.id === op.node ? { ...n, [op.op + "s"]: (n[op.op + "s"] || 0) + 1 } : n;
          return {
            ...sh,
            primary: bump(sh.primary),
            replicas: sh.replicas.map(bump),
          };
        });
        return { ...s, shards };
      });
    });
    return () => off();
  }, []);

  if (!snap) {
    return (
      <div className="border-2 border-black bg-white p-3 text-xs font-mono">
        Loading cluster…
      </div>
    );
  }

  const Node = ({ n, kind, shard }) => {
    const pulsed = pulses[n.id] && Date.now() - pulses[n.id] < 1500;
    const isPrimary = kind === "primary";
    return (
      <div
        data-testid={`db-node-${n.id}`}
        className={`relative border-2 border-black px-2 py-1.5 text-center font-mono text-[10px] transition-colors ${
          isPrimary ? "bg-[#0D47A1] text-white" : "bg-white text-black"
        }`}
        style={{
          boxShadow: pulsed
            ? `0 0 0 3px ${isPrimary ? "#FFC107" : "#0D47A1"}`
            : "2px 2px 0px rgba(0,0,0,1)",
        }}
      >
        <div className="font-bold uppercase tracking-wider">
          {isPrimary ? "PRI" : "REP"}<span className="opacity-60"> · s{shard}</span>
        </div>
        <div className="text-[9px] mt-0.5 opacity-80">
          r:{n.reads || 0} · w:{n.writes || 0}
        </div>
      </div>
    );
  };

  return (
    <div className="border-2 border-black bg-white" data-testid="db-cluster">
      <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest flex items-center justify-between">
        <span>MongoDB Cluster · 3 shards × replica-set</span>
        <span className="font-mono text-[10px] text-gray-500">
          hash(key) % 3 → shard
        </span>
      </div>

      <div className="p-4 grid grid-cols-1 md:grid-cols-3 gap-4">
        {snap.shards.map((sh) => (
          <div key={sh.shard} className="border border-gray-400 p-3 bg-[#F8F9FA]"
            data-testid={`db-shard-${sh.shard}`}>
            <div className="text-[10px] font-mono uppercase tracking-widest text-gray-500 mb-2">
              shard {sh.shard}
            </div>
            <div className="space-y-2">
              <Node n={sh.primary} kind="primary" shard={sh.shard} />
              <div className="flex items-center justify-center text-[9px] text-gray-400 font-mono">
                ↓ replication ↓
              </div>
              <div className="grid grid-cols-2 gap-2">
                {sh.replicas.map((r) => (
                  <Node key={r.id} n={r} kind="replica" shard={sh.shard} />
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="border-t-2 border-black bg-black text-green-400 px-3 py-2 font-mono text-[10px] max-h-32 overflow-y-auto">
        <div className="text-gray-500 mb-1">// recent shard ops (live)</div>
        {recent.length === 0 && <div className="text-gray-600">// no ops yet…</div>}
        {recent.slice(0, 12).map((o, i) => (
          <div key={i} data-testid="db-op-entry">
            <span className="text-gray-500">[{new Date(o.ts * 1000).toISOString().split("T")[1].slice(0, 8)}]</span>{" "}
            <span className={o.op === "write" ? "text-yellow-300" : "text-cyan-300"}>{o.op.toUpperCase()}</span>{" "}
            <span className="text-blue-300">{o.collection}</span>{" "}
            <span className="text-gray-400">→</span>{" "}
            <span className="text-pink-300">shard{o.shard}</span>{" "}
            <span className="text-gray-400">({o.node})</span>{" "}
            <span className="text-gray-500">key={o.key}</span>
          </div>
        ))}
      </div>
    </div>
  );
}



// for cv
// WHY THIS COMPONENT IS ACTUALLY VERY GOOD
// It demonstrates:
// distributed systems
// realtime architecture
// optimistic UI
// polling + streaming hybrid
// replica sets
// sharding
// fault tolerance
// event-driven systems
// reactive rendering
// This is genuinely close to production engineering concepts.





