import React, { useCallback, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { useDropzone } from "react-dropzone";
import { listFiles, uploadFile, fileDownloadUrl } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { CloudArrowUp, FileArrowDown, FilePlus } from "@phosphor-icons/react";

function fmtSize(n) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / 1024 / 1024).toFixed(2)} MB`;
  return `${(n / 1024 / 1024 / 1024).toFixed(2)} GB`;
}

export default function Files() {
  const { chatId } = useAuth();
  const [files, setFiles] = useState([]);
  const [uploading, setUploading] = useState([]);
  const [filter, setFilter] = useState("all");

  const refresh = async () => {
    try {
      const r = await listFiles();
      setFiles(r.files || []);
    } catch (e) {
      // ignore
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const onDrop = useCallback(
    async (accepted) => {
      for (const f of accepted) {
        const id = `up-${Date.now()}-${f.name}`;
        setUploading((u) => [...u, { id, name: f.name, progress: 0 }]);
        try {
          await uploadFile(f, chatId, (p) =>
            setUploading((u) => u.map((x) => (x.id === id ? { ...x, progress: p } : x))),
          );
          setUploading((u) => u.filter((x) => x.id !== id));
          refresh();
        } catch (e) {
          setUploading((u) =>
            u.map((x) => (x.id === id ? { ...x, error: e.message || "erro" } : x)),
          );
        }
      }
    },
    [chatId],
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop });

  const filtered = files.filter((f) => filter === "all" || f.kind === filter);

  return (
    <Shell title="Cofre de Arquivos" overline="VAULT">
      <div className="px-8 py-6 max-w-6xl">
        <div
          {...getRootProps({})}
          className={`border-2 border-dashed p-10 text-center transition-colors cursor-pointer ${
            isDragActive
              ? "border-ember-600 bg-ember-950/20"
              : "border-ink-800 bg-ink-900/40 hover:border-ember-700"
          }`}
          data-testid="file-dropzone"
        >
          <input {...getInputProps()} />
          <CloudArrowUp size={40} className="mx-auto mb-3 text-ember-500" />
          <div className="font-display text-lg font-bold">
            Arraste arquivos aqui ou clique para selecionar
          </div>
          <div className="font-mono text-xs text-ink-400 mt-2">
            Sem limite de 20 MB do Telegram. Uploads grandes são suportados.
          </div>
        </div>

        {uploading.length > 0 && (
          <div className="mt-4 space-y-2" data-testid="upload-progress">
            {uploading.map((u) => (
              <div key={u.id} className="bg-ink-900 border border-ink-800 p-3">
                <div className="flex justify-between font-mono text-xs">
                  <span>{u.name}</span>
                  <span className="text-ember-400">{u.progress}%</span>
                </div>
                <div className="h-1 bg-ink-800 mt-2">
                  <div
                    className="h-full bg-ember-500 transition-all"
                    style={{ width: `${u.progress}%` }}
                  />
                </div>
                {u.error && <div className="text-red-400 text-xs mt-1">⚠ {u.error}</div>}
              </div>
            ))}
          </div>
        )}

        <div className="mt-8 flex items-center gap-2">
          <FilterTab active={filter === "all"} onClick={() => setFilter("all")}>
            Todos ({files.length})
          </FilterTab>
          <FilterTab active={filter === "upload"} onClick={() => setFilter("upload")}>
            Enviados
          </FilterTab>
          <FilterTab
            active={filter === "generated"}
            onClick={() => setFilter("generated")}
          >
            Gerados
          </FilterTab>
        </div>

        <div className="mt-4 border border-ink-800" data-testid="files-table">
          <div className="grid grid-cols-12 px-4 py-2 bg-ink-900 border-b border-ink-800 overline !text-ink-400">
            <div className="col-span-6">Arquivo</div>
            <div className="col-span-2">Tipo</div>
            <div className="col-span-2">Tamanho</div>
            <div className="col-span-2">Ação</div>
          </div>
          {filtered.length === 0 && (
            <div className="p-10 text-center text-ink-500 font-mono text-sm">
              Nenhum arquivo ainda.
            </div>
          )}
          {filtered.map((f) => (
            <div
              key={f.id}
              className="grid grid-cols-12 px-4 py-3 border-b border-ink-800 items-center hover:bg-ink-900/60"
            >
              <div className="col-span-6 font-mono text-sm truncate">
                <FilePlus size={14} className="inline mr-2 text-ember-500" />
                {f.name}
              </div>
              <div className="col-span-2 font-mono text-xs text-ink-400">
                {f.kind === "generated" ? "🤖 gerado" : "📥 upload"}
              </div>
              <div className="col-span-2 font-mono text-xs text-ink-400">
                {fmtSize(f.size || 0)}
              </div>
              <div className="col-span-2">
                <a
                  href={fileDownloadUrl(f.id)}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-ember-500 hover:text-ember-400 font-mono text-xs"
                  data-testid={`download-${f.id}`}
                >
                  <FileArrowDown size={14} /> Baixar
                </a>
              </div>
            </div>
          ))}
        </div>
      </div>
    </Shell>
  );
}

function FilterTab({ active, onClick, children }) {
  return (
    <button
      onClick={onClick}
      className={`px-4 py-1.5 font-mono text-xs uppercase tracking-wider border transition-colors ${
        active
          ? "bg-ember-950 border-ember-600 text-ember-300"
          : "bg-transparent border-ink-800 text-ink-400 hover:border-ink-600 hover:text-ink-200"
      }`}
    >
      {children}
    </button>
  );
}
