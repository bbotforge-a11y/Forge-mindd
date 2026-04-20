import React from "react";
import Sidebar from "./Sidebar";

export default function Shell({ children, title, overline }) {
  return (
    <div className="min-h-screen bg-ink-950 text-ink-50">
      <Sidebar />
      <main className="ml-64 min-h-screen flex flex-col">
        <header className="h-14 border-b border-ink-800 px-8 flex items-center justify-between bg-ink-950/80 backdrop-blur-sm sticky top-0 z-20">
          <div>
            {overline && <div className="overline">{overline}</div>}
            <h1 className="font-display text-xl font-bold leading-tight">{title}</h1>
          </div>
          <div className="font-mono text-[11px] text-ink-500">
            {new Date().toLocaleString()}
          </div>
        </header>
        <div className="flex-1 flex flex-col">{children}</div>
      </main>
    </div>
  );
}
