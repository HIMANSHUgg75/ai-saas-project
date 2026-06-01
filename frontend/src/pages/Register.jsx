import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";

export default function Register() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const { register } = useAuth();
  const nav = useNavigate();

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setErr("");
    const r = await register(email, password, name);
    setBusy(false);
    if (r.ok) nav("/dashboard");
    else setErr(r.error);
  };

  return (
    <div className="min-h-screen bg-[#F8F9FA] flex items-center justify-center px-4">
      <div className="w-full max-w-md border-2 border-black bg-white shadow-[6px_6px_0px_#000]">
        <div className="border-b-2 border-black px-5 py-3 bg-black text-white">
          <div className="text-xs font-mono uppercase tracking-widest opacity-70">architect.bank :: auth</div>
          <div className="text-xl font-bold tracking-tight mt-0.5">Create account</div>
        </div>
        <form onSubmit={submit} className="p-5 space-y-3">
          <label className="block">
            <div className="text-[11px] font-mono uppercase tracking-widest mb-1">name</div>
            <input
              data-testid="register-name-input"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full border-2 border-black px-2 py-1.5 font-mono text-sm focus:outline-none focus:bg-yellow-50"
            />
          </label>
          <label className="block">
            <div className="text-[11px] font-mono uppercase tracking-widest mb-1">email</div>
            <input
              data-testid="register-email-input"
              type="email" required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full border-2 border-black px-2 py-1.5 font-mono text-sm focus:outline-none focus:bg-yellow-50"
            />
          </label>
          <label className="block">
            <div className="text-[11px] font-mono uppercase tracking-widest mb-1">password (min 4)</div>
            <input
              data-testid="register-password-input"
              type="password" required minLength={4}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full border-2 border-black px-2 py-1.5 font-mono text-sm focus:outline-none focus:bg-yellow-50"
            />
          </label>
          {err && (
            <div className="border border-red-700 bg-red-50 px-2 py-1 text-xs font-mono text-red-700"
              data-testid="register-error">{err}</div>
          )}
          <button
            data-testid="register-submit-btn"
            disabled={busy}
            className="w-full bg-black text-white py-2 font-bold text-sm uppercase tracking-widest hover:bg-gray-800 disabled:opacity-60"
          >
            {busy ? "Creating…" : "Create account"}
          </button>
          <div className="text-xs font-mono text-gray-500 pt-2 border-t border-gray-300">
            already have an account? <Link to="/login" className="underline" data-testid="login-link">sign in</Link>
          </div>
        </form>
      </div>
    </div>
  );
}
