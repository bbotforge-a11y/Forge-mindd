import React, { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { listApprovals, decideApproval } from "@/lib/api";
import { ShieldCheck, Check, X } from "@phosphor-icons/react";

export default function Approvals() {
  const [items, setItems] = useState([]);

  const refresh = async () => {
    try {
      const r = await listApprovals();
      setItems(r.approvals || []);
    } catch (e) {
      // ignore
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const decide = async (id, decision) => {
    await decideApproval(id, decision);
    refresh();
  };

  const pending = items.filter((i) => i.status === "pending");
  const history = items.filter((i) => i.status !== "pending");

  return (
    <Shell title="Gatekeeper" overline="SECURITY QUEUE">
      <div className="px-8 py-6 max-w-4xl">
        <div className="mb-4 flex items-center gap-3">
          <div className="w-9 h-9 bg-ember-950 border border-ember-600 flex items-center justify-center">
            <ShieldCheck size={18} color="#F97316" />
          </div>
          <div>
            <div className="overline">Pendentes</div>
            <div className="font-mono text-xs text-ink-400">
              {pending.length} aguardando decisão
            </div>
          </div>
        </div>

        <div className="space-y-3 mb-10" data-testid="approvals-pending">
          {pending.length === 0 && (
            <div className="bg-ink-900 border border-ink-800 p-8 text-center font-mono text-sm text-ink-500">
              Nenhuma ação crítica pendente. Tudo calmo na forja.
            </div>
          )}
          {pending.map((a) => (
            <div
              key={a.id}
              className="bg-ink-900 border border-ink-800 border-l-4 border-l-ember-600 stripe-pending p-4"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1">
                  <div className="overline mb-1">Ação: {a.action}</div>
                  <pre className="font-mono text-xs text-ink-300 bg-ink-950 border border-ink-800 p-3 overflow-x-auto">
                    {JSON.stringify(a.payload, null, 2)}
                  </pre>
                  <div className="font-mono text-[10px] text-ink-500 mt-2">
                    solicitado por {a.requested_by} ·{" "}
                    {new Date(a.created_at).toLocaleString()}
                  </div>
                </div>
                <div className="flex flex-col gap-2">
                  <button
                    onClick={() => decide(a.id, "approved")}
                    className="px-3 py-1.5 bg-ember-600 hover:bg-ember-500 text-white font-bold uppercase text-xs tracking-wider flex items-center gap-1.5"
                    data-testid={`approve-${a.id}`}
                  >
                    <Check size={14} weight="bold" /> Aprovar
                  </button>
                  <button
                    onClick={() => decide(a.id, "rejected")}
                    className="px-3 py-1.5 bg-transparent border border-ink-700 hover:border-red-500 text-ink-300 hover:text-red-400 uppercase text-xs tracking-wider flex items-center gap-1.5"
                    data-testid={`reject-${a.id}`}
                  >
                    <X size={14} weight="bold" /> Rejeitar
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>

        <div className="overline mb-3">Histórico</div>
        <div className="space-y-2" data-testid="approvals-history">
          {history.length === 0 && (
            <div className="font-mono text-xs text-ink-500">Nenhuma decisão registrada.</div>
          )}
          {history.map((a) => (
            <div
              key={a.id}
              className="bg-ink-900 border border-ink-800 p-3 flex items-center justify-between"
            >
              <div className="font-mono text-xs">
                <span
                  className={`mr-2 ${
                    a.status === "approved" ? "text-ember-400" : "text-red-400"
                  }`}
                >
                  {a.status === "approved" ? "✓ aprovado" : "✗ rejeitado"}
                </span>
                <span className="text-ink-300">{a.action}</span>
              </div>
              <div className="font-mono text-[10px] text-ink-500">
                {a.decided_at ? new Date(a.decided_at).toLocaleString() : "—"}
              </div>
            </div>
          ))}
        </div>
      </div>
    </Shell>
  );
}
