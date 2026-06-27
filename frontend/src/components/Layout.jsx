import React from "react";
import { NavLink } from "react-router-dom";

export default function Layout({ children }) {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
          <div className="text-lg font-semibold">SaaS Analytics AI</div>
          <nav className="flex flex-wrap items-center gap-3 text-sm font-medium text-slate-700">
            <NavLink to="/dashboard" className="rounded px-3 py-2 hover:bg-slate-100">Dashboard</NavLink>
            <NavLink to="/banking" className="rounded px-3 py-2 hover:bg-slate-100">Banking</NavLink>
            <NavLink to="/system" className="rounded px-3 py-2 hover:bg-slate-100">System</NavLink>
            <NavLink to="/concepts" className="rounded px-3 py-2 hover:bg-slate-100">Concepts</NavLink>
            <NavLink to="/walkthrough" className="rounded px-3 py-2 hover:bg-slate-100">Walkthrough</NavLink>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        {children}
      </main>
    </div>
  );
}
