import React, { useEffect, useState } from "react";
import api, { formatApiError } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function ServiceHealthPanel() {
  const [services, setServices] = useState([]);
  const [err, setErr] = useState(null);
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const refresh = async () => {
    try {
      const r = await api.get("/system/services");
      setServices(r.data.services);
    } catch (e) {
      setErr(formatApiError(e.response?.data?.detail) || e.message);
    }
  };

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 3500);
    return () => clearInterval(id);
  }, []);

  const toggle = async (name, status) => {
    try {
      await api.post(`/system/services/${name}/toggle`, { status });
      refresh();
    } catch (e) {
      setErr(formatApiError(e.response?.data?.detail) || e.message);
    }
  };

  return (
    <div className="border-2 border-black bg-white" data-testid="service-health-panel">
      <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest">
        Service Health
      </div>
      <div className="divide-y divide-gray-200">
        {services.map((s) => {
          const statusColor = s.status === "up"
            ? "bg-green-500"
            : s.status === "degraded"
            ? "bg-yellow-400"
            : "bg-red-500";
          const breakerColor = s.breaker.state === "closed"
            ? "text-green-700"
            : s.breaker.state === "open"
            ? "text-red-700"
            : "text-yellow-700";
          return (
            <div key={s.service} className="px-3 py-2.5 text-xs font-mono"
              data-testid={`health-status-${s.service}`}>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className={`inline-block w-2 h-2 rounded-full ${statusColor}`} />
                  <span className="font-semibold uppercase tracking-wider">{s.service}</span>
                </div>
                <span className={`text-[10px] uppercase ${breakerColor}`}>
                  CB:{s.breaker.state}
                </span>
              </div>
              <div className="mt-1 grid grid-cols-3 gap-2 text-[10px] text-gray-600">
                <div>req <span className="text-black">{s.telemetry.requests}</span></div>
                <div>err <span className="text-black">{s.telemetry.errors}</span></div>
                <div>p95 <span className="text-black">{s.telemetry.p95_latency_ms}ms</span></div>
              </div>
              {isAdmin && (
                <div className="mt-2 flex gap-1">
                  {["up", "degraded", "down"].map((st) => (
                    <button
                      key={st}
                      data-testid={`toggle-${s.service}-${st}`}
                      onClick={() => toggle(s.service, st)}
                      className={`px-2 py-0.5 text-[10px] border border-black uppercase tracking-wider hover:bg-gray-100 ${
                        s.status === st ? "bg-black text-white" : "bg-white text-black"
                      }`}
                    >
                      {st}
                    </button>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
      {err && (
        <div className="border-t-2 border-red-600 bg-red-50 px-3 py-2 text-[11px] font-mono text-red-700">
          {err}
        </div>
      )}
    </div>
  );
}
