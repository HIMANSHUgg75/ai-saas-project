import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import {
  Activity, Network, Wallet, Terminal, BookOpen, Code2, LogOut, Shield,
} from "lucide-react";

const items = [
  { to: "/dashboard",      label: "Architecture",   icon: Network },
  { to: "/banking",        label: "Banking Ops",    icon: Wallet },
  { to: "/system",         label: "Sys Health",     icon: Activity },
  { to: "/concepts",       label: "Concepts",       icon: BookOpen },
  { to: "/walkthrough",    label: "Code Walkthrough", icon: Code2 },
];

export default function Layout({ children }) {
  const { user, logout } = useAuth();
  const nav = useNavigate();

  const handleLogout = async () => {
    await logout();
    nav("/login");
  };

  return (
    <div className="min-h-screen bg-[#F8F9FA] text-[#121212] flex">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 border-r-2 border-black bg-white flex flex-col">
        <div className="border-b-2 border-black px-4 py-4">
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5" />
            <div>
              <div className="text-sm font-bold tracking-tight">ARCHITECT BANK</div>
              <div className="text-[10px] font-mono text-gray-500 tracking-widest uppercase">
                System Design Lab
              </div>
            </div>
          </div>
        </div>

        <nav className="flex-1 py-2">
          {items.map((it) => (
            <NavLink
              key={it.to}
              to={it.to}
              data-testid={`nav-${it.to.slice(1)}`}
              className={({ isActive }) =>
                `flex items-center gap-3 px-4 py-2.5 text-sm border-l-4 transition-colors ${
                  isActive
                    ? "border-black bg-gray-100 font-semibold"
                    : "border-transparent text-gray-600 hover:bg-gray-50 hover:text-black"
                }`
              }
            >
              <it.icon className="w-4 h-4" strokeWidth={2.25} />
              {it.label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t-2 border-black px-4 py-3 text-xs">
          <div className="font-mono text-gray-500">{user?.email}</div>
          <div className="flex items-center justify-between mt-1">
            <span className="font-mono uppercase tracking-widest text-[10px] border border-black px-1.5 py-0.5">
              {user?.role}
            </span>
            <button
              data-testid="logout-btn"
              onClick={handleLogout}
              className="flex items-center gap-1 text-xs hover:bg-gray-100 px-2 py-1 border border-black"
            >
              <LogOut className="w-3 h-3" />
              logout
            </button>
          </div>
        </div>
      </aside>

      <main className="flex-1 overflow-auto">{children}</main>
    </div>
  );
}
