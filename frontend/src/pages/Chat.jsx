import React, { useEffect, useRef, useState, useCallback } from "react";
import Shell from "@/components/Shell";
import Markdown from "@/components/Markdown";
import { useDropzone } from "react-dropzone";
import {
  PaperPlaneTilt,
  Image as ImageIcon,
  Paperclip,
  SpeakerHigh,
  X,
  Waveform,
} from "@phosphor-icons/react";
import {
  sendMessage,
  uploadFile,
  getHistory,
  audioUrl,
  fileDownloadUrl,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

function TypingDots() {
  return (
    <span className="font-mono text-ember-500 text-sm">
      <span className="dot">.</span>
      <span className="dot">.</span>
      <span className="dot">.</span>
    </span>
  );
}

function fileToDataURL(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onerror = reject;
    r.onload = () => resolve(r.result);
    r.readAsDataURL(file);
  });
}

export default function Chat() {
  const { chatId } = useAuth();
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [wantVoice, setWantVoice] = useState(false);
  const [pendingImages, setPendingImages] = useState([]); // File[]
  const [pendingFileIds, setPendingFileIds] = useState([]); // file_record[]
  const scrollRef = useRef(null);

  useEffect(() => {
    (async () => {
      try {
        const r = await getHistory(200);
        setMessages(r.messages || []);
      } catch (e) {
        // ignore
      }
    })();
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, sending]);

  const onDrop = useCallback(
    async (accepted) => {
      for (const f of accepted) {
        if (f.type.startsWith("image/")) {
          setPendingImages((prev) => [...prev, f]);
        } else {
          // upload immediately and store the record id
          try {
            const rec = await uploadFile(f, chatId);
            setPendingFileIds((prev) => [...prev, rec]);
          } catch (e) {
            console.error("upload failed", e);
          }
        }
      }
    },
    [chatId],
  );
  const { getRootProps, getInputProps, isDragActive, open } = useDropzone({
    onDrop,
    noClick: true,
    noKeyboard: true,
  });

  const send = async () => {
    if (sending) return;
    if (!text.trim() && pendingImages.length === 0 && pendingFileIds.length === 0) return;
    setSending(true);

    // build optimistic user message
    const atts = [
      ...pendingImages.map(() => ({ kind: "image" })),
      ...pendingFileIds.map((f) => ({ kind: "file", file_id: f.id, name: f.name })),
    ];
    const optimistic = {
      id: `tmp-${Date.now()}`,
      role: "user",
      text,
      attachments: atts,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimistic]);

    const imagesBase64 = [];
    for (const f of pendingImages) {
      imagesBase64.push(await fileToDataURL(f));
    }

    const payload = {
      chat_id: chatId,
      text,
      images_base64: imagesBase64,
      file_ids: pendingFileIds.map((f) => f.id),
      want_voice: wantVoice,
    };
    setText("");
    setPendingImages([]);
    setPendingFileIds([]);
    try {
      const r = await sendMessage(payload);
      const assistantMsg = {
        id: `r-${Date.now()}`,
        role: "assistant",
        text: r.reply,
        attachments: r.attachments || [],
        audio_url: r.audio_url || null,
        created_at: new Date().toISOString(),
        meta: { intent: r.intent },
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          text: `[Erro: ${e.message || "falha na requisição"}]`,
          created_at: new Date().toISOString(),
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const onKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <Shell title="Chat com Forge Mind" overline="COMMAND LINE">
      <div
        {...getRootProps({})}
        className={`flex-1 flex flex-col relative ${
          isDragActive ? "bg-ember-950/20" : ""
        }`}
        data-testid="chat-container"
      >
        <input {...getInputProps()} />
        {isDragActive && (
          <div className="absolute inset-0 border-2 border-dashed border-ember-600 bg-ember-950/30 z-10 flex items-center justify-center pointer-events-none">
            <div className="font-display font-bold text-2xl text-ember-400">
              Solte aqui para anexar
            </div>
          </div>
        )}

        <div
          ref={scrollRef}
          className="flex-1 overflow-y-auto px-8 py-6"
          data-testid="chat-messages"
        >
          <div className="max-w-4xl mx-auto space-y-4">
            {messages.length === 0 && (
              <div className="py-20 text-center">
                <div className="overline mb-3">Começar</div>
                <div className="font-display text-3xl font-black mb-4">
                  Fale comigo.
                </div>
                <p className="font-mono text-sm text-ink-400 max-w-xl mx-auto leading-relaxed">
                  Analisa imagens, lê PDFs/códigos, gera bots de Discord, cria sites,
                  aprende com exemplos. Sem comandos fixos — linguagem natural.
                </p>
              </div>
            )}

            {messages.map((m) => (
              <MessageBubble key={m.id} m={m} />
            ))}

            {sending && (
              <div className="border-l-2 border-ember-600 pl-4 py-2">
                <div className="overline mb-1">Forge Mind</div>
                <TypingDots />
              </div>
            )}
          </div>
        </div>

        {/* Pending attachments preview */}
        {(pendingImages.length > 0 || pendingFileIds.length > 0) && (
          <div className="border-t border-ink-800 bg-ink-900/60 px-8 py-3">
            <div className="max-w-4xl mx-auto flex flex-wrap gap-2">
              {pendingImages.map((f, idx) => (
                <div
                  key={`img-${idx}`}
                  className="flex items-center gap-2 bg-ink-950 border border-ink-800 px-3 py-1.5 text-xs font-mono"
                >
                  <ImageIcon size={14} />
                  <span>{f.name}</span>
                  <button
                    className="text-ink-500 hover:text-ink-100"
                    onClick={() =>
                      setPendingImages((prev) => prev.filter((_, i) => i !== idx))
                    }
                  >
                    <X size={12} />
                  </button>
                </div>
              ))}
              {pendingFileIds.map((f, idx) => (
                <div
                  key={`file-${idx}`}
                  className="flex items-center gap-2 bg-ink-950 border border-ink-800 px-3 py-1.5 text-xs font-mono"
                >
                  <Paperclip size={14} />
                  <span>{f.name}</span>
                  <button
                    className="text-ink-500 hover:text-ink-100"
                    onClick={() =>
                      setPendingFileIds((prev) => prev.filter((_, i) => i !== idx))
                    }
                  >
                    <X size={12} />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Input bar */}
        <div className="border-t border-ink-800 bg-ink-950 px-8 py-4">
          <div className="max-w-4xl mx-auto">
            <div className="flex items-end gap-3">
              <textarea
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={onKeyDown}
                placeholder='Escreva algo. Ex: "Analise este PDF" ou "Crie um bot de Discord que responda !ping"'
                className="flex-1 bg-ink-900 border border-ink-800 px-4 py-3 text-ink-50 font-body focus:outline-none focus:border-ember-600 focus:ring-1 focus:ring-ember-600 resize-none min-h-[52px] max-h-40"
                rows={2}
                data-testid="chat-input"
              />
              <div className="flex items-center gap-2">
                <button
                  onClick={open}
                  title="Anexar arquivo ou imagem"
                  className="w-11 h-11 bg-ink-900 border border-ink-800 hover:border-ember-600 text-ink-300 hover:text-ember-500 flex items-center justify-center transition-colors"
                  data-testid="chat-attach-button"
                  type="button"
                >
                  <Paperclip size={18} />
                </button>
                <button
                  onClick={() => setWantVoice((v) => !v)}
                  title="Responder com voz"
                  className={`w-11 h-11 border flex items-center justify-center transition-colors ${
                    wantVoice
                      ? "bg-ember-600 border-ember-600 text-white"
                      : "bg-ink-900 border-ink-800 text-ink-300 hover:border-ember-600 hover:text-ember-500"
                  }`}
                  data-testid="chat-voice-toggle"
                  type="button"
                >
                  <Waveform size={18} weight={wantVoice ? "fill" : "regular"} />
                </button>
                <button
                  onClick={send}
                  disabled={sending}
                  className="h-11 px-5 bg-ember-600 hover:bg-ember-500 text-white font-bold uppercase text-xs tracking-wider flex items-center gap-2 disabled:bg-ink-800 disabled:text-ink-500 transition-colors"
                  data-testid="chat-send-button"
                  type="button"
                >
                  <PaperPlaneTilt size={16} weight="fill" />
                  Enviar
                </button>
              </div>
            </div>
            <div className="mt-2 font-mono text-[10px] text-ink-500 flex items-center gap-4">
              <span>Enter p/ enviar · Shift+Enter p/ nova linha</span>
              <span>Arraste arquivos para anexar</span>
              {wantVoice && (
                <span className="text-ember-500">✦ resposta em voz ativada</span>
              )}
            </div>
          </div>
        </div>
      </div>
    </Shell>
  );
}

function MessageBubble({ m }) {
  const isUser = m.role === "user";
  if (isUser) {
    return (
      <div className="flex justify-end" data-testid="msg-user">
        <div className="max-w-[75%] bg-ink-900 border border-ink-800 p-4 text-ink-200">
          <div className="overline mb-1 !text-ink-500">Você</div>
          <div className="whitespace-pre-wrap">{m.text}</div>
          {m.attachments?.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {m.attachments.map((a, i) => (
                <span
                  key={i}
                  className="font-mono text-[10px] bg-ink-950 border border-ink-800 px-2 py-0.5 text-ink-400"
                >
                  {a.kind === "image"
                    ? "🖼 imagem"
                    : a.kind === "images"
                    ? `🖼 ${a.count}`
                    : `📎 ${a.name || "arquivo"}`}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  }
  return (
    <div className="border-l-2 border-ember-600 pl-4 py-2" data-testid="msg-assistant">
      <div className="overline mb-2">Forge Mind</div>
      <Markdown text={m.text || ""} />
      {m.audio_url && (
        <div className="mt-3 flex items-center gap-2">
          <SpeakerHigh size={14} className="text-ember-500" />
          <audio
            src={audioUrl(m.audio_url)}
            controls
            className="h-8 max-w-sm"
            data-testid="msg-audio"
          />
        </div>
      )}
      {m.attachments?.length > 0 && (
        <div className="mt-3 space-y-1.5">
          {m.attachments.map((a, i) => (
            <a
              key={i}
              href={a.file_id ? fileDownloadUrl(a.file_id) : undefined}
              className="inline-flex items-center gap-2 font-mono text-xs bg-ink-900 border border-ink-800 px-3 py-1.5 text-ember-400 hover:bg-ink-800 hover:border-ember-600 transition-colors"
              target="_blank"
              rel="noreferrer"
              data-testid="msg-attachment"
            >
              📦 {a.name}
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
