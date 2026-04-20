import React, { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { listMemory, addMemory, deleteMemory } from "@/lib/api";
import { Brain, Plus, Trash } from "@phosphor-icons/react";

export default function Memory() {
  const [items, setItems] = useState([]);
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);

  const refresh = async () => {
    try {
      const r = await listMemory();
      setItems(r.memories || []);
    } catch (e) {
      // ignore
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const add = async () => {
    if (!text.trim()) return;
    setSaving(true);
    try {
      await addMemory(text.trim());
      setText("");
      await refresh();
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id) => {
    if (!window.confirm("Apagar essa memória?")) return;
    await deleteMemory(id);
    refresh();
  };

  return (
    <Shell title="Memória de longo prazo" overline="NEURAL CORE">
      <div className="px-8 py-6 max-w-4xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-9 h-9 bg-ember-950 border border-ember-600 flex items-center justify-center">
            <Brain size={18} color="#F97316" />
          </div>
          <div>
            <div className="overline">ChromaDB</div>
            <div className="font-mono text-xs text-ink-400">
              {items.length} memórias armazenadas
            </div>
          </div>
        </div>

        <div className="bg-ink-900 border border-ink-800 p-5 mb-8">
          <div className="overline mb-3">Ensinar algo novo</div>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={3}
            placeholder="Ex.: Sempre uso discord.py 2.x, nunca pycord."
            className="w-full bg-ink-950 border border-ink-800 px-3 py-2 text-ink-50 font-body focus:outline-none focus:border-ember-600 focus:ring-1 focus:ring-ember-600 resize-none"
            data-testid="memory-input"
          />
          <div className="flex justify-end mt-3">
            <button
              onClick={add}
              disabled={saving || !text.trim()}
              className="px-4 py-2 bg-ember-600 hover:bg-ember-500 text-white font-bold uppercase text-xs tracking-wider flex items-center gap-2 disabled:bg-ink-800 disabled:text-ink-500"
              data-testid="memory-add-button"
            >
              <Plus size={14} weight="bold" />
              {saving ? "Memorizando..." : "Memorizar"}
            </button>
          </div>
        </div>

        <div className="space-y-3" data-testid="memory-list">
          {items.length === 0 && (
            <div className="text-center py-12 text-ink-500 font-mono text-sm">
              Nenhuma memória ainda. Ensine algo acima ou use "Aprenda que..." no chat.
            </div>
          )}
          {items.map((m) => (
            <div
              key={m.id}
              className="bg-ink-900 border-l-2 border-ember-800 border border-ink-800 p-4 flex gap-4"
            >
              <div className="flex-1">
                <div className="font-body text-ink-100 leading-relaxed whitespace-pre-wrap">
                  {m.text}
                </div>
                <div className="font-mono text-[10px] text-ink-500 mt-2 space-x-3">
                  <span>src: {m.metadata?.source || "—"}</span>
                  <span>kind: {m.metadata?.kind || "—"}</span>
                  <span>
                    at:{" "}
                    {m.metadata?.created_at
                      ? new Date(m.metadata.created_at).toLocaleString()
                      : "—"}
                  </span>
                </div>
              </div>
              <button
                onClick={() => remove(m.id)}
                className="w-8 h-8 text-ink-500 hover:text-red-400 hover:bg-ink-950 flex items-center justify-center self-start"
                title="Apagar"
                data-testid={`memory-delete-${m.id}`}
              >
                <Trash size={16} />
              </button>
            </div>
          ))}
        </div>
      </div>
    </Shell>
  );
}
