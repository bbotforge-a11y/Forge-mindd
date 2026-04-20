import React from "react";
import { useAuth } from "@/lib/auth";
import { Flame } from "@phosphor-icons/react";

export default function Login() {
  const { login, loading, error } = useAuth();
  const [value, setValue] = React.useState("");

  const submit = async (e) => {
    e.preventDefault();
    if (!value.trim()) return;
    await login(value.trim());
  };

  return (
    <div
      className="min-h-screen w-full flex items-stretch text-ink-50 grain"
      data-testid="login-page"
    >
      {/* Left: embers background */}
      <div
        className="hidden md:block md:w-1/2 relative"
        style={{
          backgroundImage:
            "url('https://images.pexels.com/photos/10992878/pexels-photo-10992878.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=900&w=1200')",
          backgroundSize: "cover",
          backgroundPosition: "center",
        }}
      >
        <div className="absolute inset-0 bg-black/75" />
        <div className="absolute inset-0 flex flex-col justify-end p-12">
          <div className="overline mb-4">Acesso restrito</div>
          <h1 className="font-display text-5xl font-black leading-[0.95] mb-6">
            FORGE<br />MIND.
          </h1>
          <p className="font-mono text-sm text-ink-300 max-w-md leading-relaxed">
            Comando privado para o dono do BotForge. Visão multimodal, voz, memória
            de longo prazo e geração de código — tudo em linguagem natural.
          </p>
        </div>
      </div>

      {/* Right: auth */}
      <div className="flex-1 flex items-center justify-center p-8 bg-ink-950">
        <form
          onSubmit={submit}
          className="w-full max-w-sm"
          data-testid="login-form"
        >
          <div className="flex items-center gap-3 mb-10">
            <div className="w-10 h-10 bg-ember-950 border border-ember-600 flex items-center justify-center glow-ember">
              <Flame size={22} weight="fill" color="#F97316" />
            </div>
            <div>
              <div className="overline">System / Auth</div>
              <div className="font-display font-bold text-xl">Forge Mind</div>
            </div>
          </div>

          <div className="mb-2">
            <label className="overline block mb-2" htmlFor="chatid">
              Telegram Chat ID
            </label>
            <input
              id="chatid"
              data-testid="login-chatid-input"
              type="text"
              value={value}
              onChange={(e) => setValue(e.target.value)}
              placeholder="Ex.: 5719850381"
              className="w-full bg-ink-900 border border-ink-800 px-4 py-3 font-mono text-ink-50 focus:outline-none focus:border-ember-600 focus:ring-1 focus:ring-ember-600 transition-colors"
              autoFocus
            />
          </div>
          <p className="font-mono text-[11px] text-ink-400 mb-6">
            Apenas o dono (admin) tem acesso. Seu ID aparece em /status no bot.
          </p>

          {error && (
            <div
              data-testid="login-error"
              className="mb-4 border border-red-800 bg-red-950/40 px-3 py-2 font-mono text-xs text-red-300"
            >
              ⚠ {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading || !value.trim()}
            data-testid="login-submit-button"
            className="w-full bg-ember-600 hover:bg-ember-500 disabled:bg-ink-800 disabled:text-ink-500 text-white font-bold py-3 tracking-wider transition-colors uppercase text-sm"
          >
            {loading ? "Autenticando..." : "Entrar no cockpit"}
          </button>

          <div className="mt-10 pt-6 border-t border-ink-800">
            <div className="overline mb-2">Status</div>
            <div className="font-mono text-xs text-ink-400 leading-relaxed">
              • LLM: gemini-2.5-flash<br />
              • TTS: Edge (pt-BR)<br />
              • Memory: ChromaDB local
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
