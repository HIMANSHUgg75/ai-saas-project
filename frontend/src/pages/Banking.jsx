import React, { useEffect, useState, useCallback } from "react";
import Layout from "@/components/Layout";
import ArchitectureCanvas from "@/components/ArchitectureCanvas";
import api, { formatApiError } from "@/lib/api";
import { useTrace } from "@/context/TraceContext";

export default function Banking() {
  const { playTrace } = useTrace();
  const [accounts, setAccounts] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [err, setErr] = useState("");

  // open account form
  const [kind, setKind] = useState("checking");
  const [deposit, setDeposit] = useState(500);

  // transfer form
  const [fromAcc, setFromAcc] = useState("");
  const [toAcc, setToAcc] = useState("");
  const [amount, setAmount] = useState(100);

  const loadAccounts = useCallback(async () => {
    try {
      const r = await api.get("/accounts");
      setAccounts(r.data.accounts);
      playTrace(r.data.trace);
      if (r.data.accounts.length && !fromAcc) setFromAcc(r.data.accounts[0].id);
      if (r.data.accounts.length > 1 && !toAcc) setToAcc(r.data.accounts[1].id);
    } catch (e) {
      setErr(formatApiError(e.response?.data?.detail) || e.message);
    }
  }, [fromAcc, toAcc, playTrace]);

  const loadTransactions = useCallback(async () => {
    try {
      const r = await api.get("/transactions");
      setTransactions(r.data.transactions);
    } catch { /* */ }
  }, []);

  useEffect(() => {
    loadAccounts();
    loadTransactions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openAccount = async (e) => {
    e.preventDefault(); setErr("");
    try {
      const r = await api.post("/accounts", { kind, initial_deposit: Number(deposit) });
      playTrace(r.data.trace);
      await loadAccounts();
    } catch (e) {
      setErr(formatApiError(e.response?.data?.detail) || e.message);
    }
  };

  const transfer = async (e) => {
    e.preventDefault(); setErr("");
    try {
      const r = await api.post("/transactions/transfer", {
        from_account: fromAcc, to_account: toAcc, amount: Number(amount),
      });
      playTrace(r.data.trace);
      await Promise.all([loadAccounts(), loadTransactions()]);
    } catch (e) {
      setErr(formatApiError(e.response?.data?.detail) || e.message);
      playTrace(e.response?.data?.trace);
    }
  };

  return (
    <Layout>
      <div className="p-6 max-w-[1600px] mx-auto">
        <h1 className="text-2xl font-bold tracking-tight">Banking Ops Terminal</h1>
        <p className="text-xs font-mono text-gray-500 mt-1 mb-5">
          Each action triggers a real saga across the simulated microservices — watch the packets fly.
        </p>

        <div className="grid grid-cols-12 gap-4">
          {/* live diagram */}
          <div className="col-span-12 lg:col-span-8">
            <ArchitectureCanvas />
          </div>

          {/* forms */}
          <div className="col-span-12 lg:col-span-4 space-y-4">
            <div className="border-2 border-black bg-white">
              <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest">
                Open account
              </div>
              <form onSubmit={openAccount} className="p-3 space-y-2 font-mono text-xs">
                <div className="flex gap-2">
                  {["checking", "savings"].map((k) => (
                    <button
                      type="button"
                      key={k}
                      data-testid={`account-kind-${k}`}
                      onClick={() => setKind(k)}
                      className={`flex-1 border-2 border-black py-1 uppercase tracking-widest ${
                        kind === k ? "bg-black text-white" : "bg-white text-black"
                      }`}
                    >
                      {k}
                    </button>
                  ))}
                </div>
                <label className="block">
                  <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">initial deposit USD</div>
                  <input
                    data-testid="deposit-input"
                    type="number" min={0}
                    value={deposit}
                    onChange={(e) => setDeposit(e.target.value)}
                    className="w-full border-2 border-black px-2 py-1"
                  />
                </label>
                <button
                  data-testid="action-open-account"
                  className="w-full bg-black text-white py-1.5 uppercase tracking-widest hover:bg-gray-800"
                >Open</button>
              </form>
            </div>

            <div className="border-2 border-black bg-white">
              <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest">
                Transfer (saga)
              </div>
              <form onSubmit={transfer} className="p-3 space-y-2 font-mono text-xs">
                <label className="block">
                  <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">from</div>
                  <select
                    data-testid="transfer-from-select"
                    value={fromAcc} onChange={(e) => setFromAcc(e.target.value)}
                    className="w-full border-2 border-black px-2 py-1 bg-white"
                  >
                    {accounts.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.kind} · {a.id.slice(0,8)} · ${a.balance}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">to</div>
                  <select
                    data-testid="transfer-to-select"
                    value={toAcc} onChange={(e) => setToAcc(e.target.value)}
                    className="w-full border-2 border-black px-2 py-1 bg-white"
                  >
                    {accounts.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.kind} · {a.id.slice(0,8)} · ${a.balance}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">amount USD</div>
                  <input
                    data-testid="transfer-amount-input"
                    type="number" min={1}
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    className="w-full border-2 border-black px-2 py-1"
                  />
                </label>
                <button
                  data-testid="action-transfer"
                  className="w-full bg-black text-white py-1.5 uppercase tracking-widest hover:bg-gray-800"
                >Transfer →</button>
                <div className="text-[10px] text-gray-500">
                  amounts ≥ $5,000 are flagged by FraudService (async event).
                </div>
              </form>
            </div>

            {err && (
              <div className="border-2 border-red-700 bg-red-50 px-3 py-2 text-xs font-mono text-red-700"
                data-testid="banking-error">
                {err}
              </div>
            )}
          </div>
        </div>

        {/* tables */}
        <div className="grid grid-cols-12 gap-4 mt-5">
          <div className="col-span-12 lg:col-span-5 border-2 border-black bg-white">
            <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest">
              Accounts
            </div>
            <table className="w-full text-left text-xs font-mono" data-testid="accounts-table">
              <thead>
                <tr className="bg-gray-100 border-b-2 border-gray-300">
                  <th className="px-2 py-1.5">ID</th>
                  <th className="px-2 py-1.5">Kind</th>
                  <th className="px-2 py-1.5 text-right">Balance</th>
                </tr>
              </thead>
              <tbody>
                {accounts.length === 0 && (
                  <tr><td colSpan={3} className="px-2 py-3 text-gray-500">// no accounts yet — open one →</td></tr>
                )}
                {accounts.map((a) => (
                  <tr key={a.id} className="border-b border-gray-200">
                    <td className="px-2 py-1 text-gray-600">{a.id.slice(0, 12)}…</td>
                    <td className="px-2 py-1 uppercase">{a.kind}</td>
                    <td className="px-2 py-1 text-right font-bold">${Number(a.balance).toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="col-span-12 lg:col-span-7 border-2 border-black bg-white">
            <div className="border-b-2 border-black px-3 py-2 bg-gray-50 text-xs font-bold uppercase tracking-widest">
              Transaction history
            </div>
            <table className="w-full text-left text-xs font-mono" data-testid="transactions-table">
              <thead>
                <tr className="bg-gray-100 border-b-2 border-gray-300">
                  <th className="px-2 py-1.5">TX</th>
                  <th className="px-2 py-1.5">From</th>
                  <th className="px-2 py-1.5">To</th>
                  <th className="px-2 py-1.5 text-right">Amount</th>
                  <th className="px-2 py-1.5">Status</th>
                </tr>
              </thead>
              <tbody>
                {transactions.length === 0 && (
                  <tr><td colSpan={5} className="px-2 py-3 text-gray-500">// no transactions yet</td></tr>
                )}
                {transactions.map((t) => (
                  <tr key={t.id} className="border-b border-gray-200">
                    <td className="px-2 py-1 text-gray-600">{t.id.slice(0, 8)}</td>
                    <td className="px-2 py-1">{t.from_account.slice(0, 8)}</td>
                    <td className="px-2 py-1">{t.to_account.slice(0, 8)}</td>
                    <td className="px-2 py-1 text-right font-bold">${Number(t.amount).toFixed(2)}</td>
                    <td className="px-2 py-1">
                      <span className="text-[10px] uppercase tracking-widest border border-black px-1.5">
                        {t.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </Layout>
  );
}
