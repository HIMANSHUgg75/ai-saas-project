import React, { useEffect, useState } from "react";
import Layout from "@/components/Layout";
import ServiceHealthPanel from "@/components/ServiceHealthPanel";
import EventLog from "@/components/EventLog";
import api from "@/lib/api";

export default function SystemHealth() {
  const [metrics, setMetrics] = useState(null);

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const r = await api.get("/system/metrics");
        if (alive) setMetrics(r.data);
      } catch { /* */ }
    };
    tick();
    const id = setInterval(tick, 2500);
    return () => { alive = false; clearInterval(id); };
  }, []);

  return (
    <Layout>
      <div className="p-6 max-w-[1600px] mx-auto">
        <h1 className="text-2xl font-bold tracking-tight">System Health & Observability</h1>
        <p className="text-xs font-mono text-gray-500 mt-1 mb-5">
          Telemetry + circuit-breaker state + event-bus topics. Admin can flip services to DOWN to see
          fault-tolerance kick in.
        </p>

        <div className="grid grid-cols-12 gap-4">
          <div className="col-span-12 lg:col-span-5">
            <ServiceHealthPanel />
          </div>
          <div className="col-span-12 lg:col-span-7 space-y-4">
            <EventLog />
            <div className="grid grid-cols-2 gap-4">
              <Card title="Cache (Redis-like)">
                {metrics?.cache && (
                  <>
                    <Row k="hits"   v={metrics.cache.hits} />
                    <Row k="misses" v={metrics.cache.misses} />
                    <Row k="keys"   v={metrics.cache.keys} />
                    <Row k="hit ratio" v={metrics.cache.hit_ratio} />
                  </>
                )}
              </Card>
              <Card title="Notifications outbox">
                <div className="space-y-1" data-testid="notifications-list">
                  {(metrics?.notifications || []).slice(0, 6).map((n, i) => (
                    <div key={i} className="text-[10px] border-b border-gray-100 pb-0.5">
                      <span className="text-gray-400">[{n.ts.split("T")[1]?.slice(0,8)}]</span>{" "}
                      <span className="uppercase text-blue-700">{n.kind}</span>{" "}
                      {n.message}
                    </div>
                  ))}
                  {(!metrics?.notifications || metrics.notifications.length === 0) && (
                    <div className="text-gray-500">// no notifications</div>
                  )}
                </div>
              </Card>
            </div>

            <Card title="Fraud flagged">
              <div className="space-y-1" data-testid="fraud-list">
                {(metrics?.fraud_flagged || []).map((f, i) => (
                  <div key={i} className="text-[10px] border-b border-gray-100 pb-0.5">
                    tx <span className="text-red-700 font-semibold">{f.transaction_id}</span> — ${f.amount}
                  </div>
                ))}
                {(!metrics?.fraud_flagged || metrics.fraud_flagged.length === 0) && (
                  <div className="text-gray-500">// nothing flagged. transfer ≥ $5000 to trigger</div>
                )}
              </div>
            </Card>
          </div>
        </div>
      </div>
    </Layout>
  );
}

const Card = ({ title, children }) => (
  <div className="border-2 border-black bg-white">
    <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest">{title}</div>
    <div className="p-3 font-mono text-[11px]">{children}</div>
  </div>
);

const Row = ({ k, v }) => (
  <div className="flex items-center justify-between border-b border-gray-100 py-0.5">
    <span className="text-gray-500">{k}</span>
    <span className="font-semibold">{v}</span>
  </div>
);
