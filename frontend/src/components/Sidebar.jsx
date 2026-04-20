import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "@/lib/auth";
import {
  ChatCircleText,
  Folder,
  Brain,
  ShieldCheck,
  GearSix,
  Flame,
  SignOut,
} from "@phosphor-icons/react";

const nav = [
  { to: "/forge-mind/chat", label: "Chat", icon: ChatCircleText, testid: "nav-chat" },
  { to: "/forge-mind/files", label: "Cofre", icon: Folder, testid: "nav-files" },
  { to: "/forge-mind/memory", label: "Memória", icon: Brain, testid: "nav-memory" },
  { to: "/forge-mind/approvals", label: "Gatekeeper", icon: ShieldCheck, testid: "nav-approvals" },
  { to: "/forge-mind/settings", label: "Config", icon: GearSix, testid: "nav-settings" },
];

export default function Sidebar() {
  const { adminName, chatId, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <aside
      className="w-64 bg-ink-950 border-r border-ink-800 flex flex-col fixed inset-y-0 left-0 z-30"
      data-testid="sidebar"
    >
      {/* Header */}
      <div className="px-5 py-5 border-b border-ink-800 flex items-center gap-3">
        <div className="w-9 h-9 bg-ember-950 border border-ember-600 flex items-center justify-center">
          <Flame size={18} weight="fill" color="#F97316" />
        </div>
        <div className="flex-1">
          <div className="font-display font-black text-lg leading-none">FORGE MIND</div>
          <div className="font-mono text-[10px] text-ink-400 mt-1">cockpit v1</div>
        </div>
      </div>

      {/* User strip */}
      <div className="px-5 py-4 border-b border-ink-800">
        <div className="overline mb-1">Admin</div>
        <div className="font-display text-sm font-bold">{adminName || "—"}</div>
        <div className="font-mono text-[11px] text-ink-400 truncate">chat_id {chatId}</div>
      </div>

      {/* Nav */}
      <nav className="flex-1 py-4 px-2 space-y-1">
        {nav.map(({ to, label, icon: Icon, testid }) => (
          <NavLink
            key={to}
            to={to}
            data-testid={testid}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 font-medium text-sm transition-colors ${
                isActive
                  ? "bg-ember-950/60 text-ember-300 border-l-2 border-ember-500"
                  : "text-ink-300 hover:bg-ink-900 hover:text-ink-50 border-l-2 border-transparent"
              }`
            }
          >
            <Icon size={18} weight="regular" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="p-3 border-t border-ink-800">
        <button
          onClick={() => {
            logout();
            navigate("/forge-mind/login");
          }}
          data-testid="logout-button"
          className="w-full flex items-center gap-2 px-3 py-2 text-sm text-ink-400 hover:text-ink-50 hover:bg-ink-900 transition-colors"
        >
          <SignOut size={16} />
          Sair
        </button>
      </div>
    </aside>
  );
}
