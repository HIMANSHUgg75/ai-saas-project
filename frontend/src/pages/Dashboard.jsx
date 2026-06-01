import React, { useEffect, useState } from "react";
import Layout from "@/components/Layout";
import ArchitectureCanvas from "@/components/ArchitectureCanvas";
import ServiceHealthPanel from "@/components/ServiceHealthPanel";
import DBCluster from "@/components/DBCluster";
import { useTrace } from "@/context/TraceContext";
import api from "@/lib/api";

export default function Dashboard() {
  const { trace, playTrace } = useTrace();
  const [metrics, setMetrics] = useState(null);

  useEffect(() => {
    let alive = true;
    const fetchMetrics = async () => {
      try {
        const r = await api.get("/system/metrics");
        if (alive) setMetrics(r.data);
      } catch { /* */ }
    };
    fetchMetrics();
    const id = setInterval(fetchMetrics, 3500);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const ping = async () => {
    try {
      const r = await api.get("/accounts");
      playTrace(r.data.trace);
    } catch (e) {
      // even errors carry traces sometimes — playTrace tolerates null
      playTrace(e.response?.data?.trace);
    }
  };

  return (
    <Layout>
      <div className="p-6 max-w-[1600px] mx-auto">
        <header className="mb-5 flex items-end justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Architecture · live topology</h1>
            <p className="text-xs font-mono text-gray-500 mt-1">
              API Gateway → Services → DB / Cache / Queue. Packets animate along the exact path each request takes.
            </p>
          </div>
          <button
            data-testid="action-ping-trace"
            onClick={ping}
            className="border-2 border-black bg-white px-3 py-1.5 text-xs font-bold uppercase tracking-widest hover:bg-gray-100"
          >
            Send test request →
          </button>
        </header>

        <div className="grid grid-cols-12 gap-4">
          <div className="col-span-12 lg:col-span-9">
            <ArchitectureCanvas />
            {trace && (
              <div className="mt-3 border-2 border-black bg-white">
                <div className="border-b-2 border-black px-3 py-1.5 bg-gray-50 text-[11px] font-bold uppercase tracking-widest">
                  Last trace · #{trace.id}
                </div>
                <div className="p-3 grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-1 font-mono text-[11px]">
                  {trace.spans.map((s, i) => (
                    <div key={i} className="flex items-center justify-between border-b border-gray-100 py-0.5">
                      <span>
                        <span className="text-gray-400">{String(i + 1).padStart(2, "0")}.</span>{" "}
                        <span className="text-blue-700">{s.service}</span>{" "}
                        <span className="text-gray-600">{s.op}</span>
                      </span>
                      <span className={`text-[10px] ${
                        s.status === "ok" ? "text-green-700" : s.status === "miss" ? "text-yellow-700" : "text-red-700"
                      }`}>
                        {s.status} · {s.ms}ms
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="col-span-12 lg:col-span-3 space-y-4">
            <ServiceHealthPanel />
            <div className="border-2 border-black bg-white" data-testid="global-metrics">
              <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest">
                Global metrics
              </div>
              <div className="p-3 font-mono text-[11px] space-y-1">
                {metrics?.global && (
                  <>
                    <Row k="uptime" v={`${metrics.global.uptime_s}s`} />
                    <Row k="requests" v={metrics.global.total_requests} />
                    <Row k="errors"   v={metrics.global.total_errors} />
                    <Row k="rps"      v={metrics.global.rps} />
                  </>
                )}
                {metrics?.cache && (
                  <>
                    <div className="mt-2 pt-2 border-t border-gray-200 text-[10px] uppercase tracking-widest text-gray-500">Cache</div>
                    <Row k="hits"   v={metrics.cache.hits} />
                    <Row k="misses" v={metrics.cache.misses} />
                    <Row k="ratio"  v={metrics.cache.hit_ratio} />
                  </>
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="mt-5">
          <DBCluster />
        </div>
      </div>
    </Layout>
  );
}

const Row = ({ k, v }) => (
  <div className="flex items-center justify-between">
    <span className="text-gray-500">{k}</span>
    <span className="font-semibold">{v}</span>
  </div>
);
