import React, { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { getSettings, patchSettings, getStats, ttsSynth, audioUrl } from "@/lib/api";
import { GearSix, SpeakerHigh, Robot } from "@phosphor-icons/react";

const VOICES = [
  { id: "pt-BR-AntonioNeural", label: "Antonio (PT-BR, masculino)" },
  { id: "pt-BR-FranciscaNeural", label: "Francisca (PT-BR, feminino)" },
  { id: "en-US-GuyNeural", label: "Guy (EN-US)" },
  { id: "en-US-JennyNeural", label: "Jenny (EN-US)" },
];

const AUTONOMY = [
  { id: "gatekeeper", label: "Gatekeeper (exige aprovação para ações críticas)" },
  { id: "manual", label: "Manual (exige aprovação para qualquer ação)" },
  { id: "auto", label: "Automático (executa sem aprovação — cuidado!)" },
];

export default function Settings() {
  const [settings, setSettings] = useState(null);
  const [stats, setStats] = useState(null);
  const [preview, setPreview] = useState("");
  const [audioSrc, setAudioSrc] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const [s, st] = await Promise.all([getSettings(), getStats()]);
        setSettings(s);
        setStats(st);
      } catch (e) {
        // ignore
      }
    })();
  }, []);

  const update = async (patch) => {
    setSaving(true);
    try {
      const s = await patchSettings(patch);
      setSettings(s);
    } finally {
      setSaving(false);
    }
  };

  const testVoice = async () => {
    try {
      const r = await ttsSynth(
        "Teste de voz do Forge Mind. Se você está ouvindo isto, tudo funciona.",
      );
      setAudioSrc(audioUrl(r.audio_url));
    } catch (e) {
      setAudioSrc("");
    }
  };

  if (!settings) return <Shell title="Configurações" overline="CONFIG" />;

  return (
    <Shell title="Configurações" overline="CONFIG">
      <div className="px-8 py-6 max-w-3xl space-y-8">
        {/* Stats */}
        <div className="grid grid-cols-3 gap-3" data-testid="settings-stats">
          <Stat label="Mensagens" value={stats?.message_count ?? "—"} />
          <Stat label="Arquivos" value={stats?.file_count ?? "—"} />
          <Stat label="Memórias" value={stats?.memory_count ?? "—"} />
        </div>

        {/* Voice */}
        <Section icon={SpeakerHigh} title="Voz (Edge TTS)">
          <Toggle
            label="Voz ativada"
            value={!!settings.voice_enabled}
            onChange={(v) => update({ voice_enabled: v })}
            testid="voice-toggle"
          />
          <div>
            <div className="overline mb-2">Voz padrão</div>
            <select
              value={settings.voice_name}
              onChange={(e) => update({ voice_name: e.target.value })}
              className="w-full bg-ink-950 border border-ink-800 px-3 py-2 text-ink-50 font-body focus:outline-none focus:border-ember-600"
              data-testid="voice-select"
            >
              {VOICES.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.label}
                </option>
              ))}
            </select>
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={testVoice}
              className="px-4 py-2 bg-transparent border border-ink-700 hover:border-ember-600 text-ink-200 uppercase text-xs tracking-wider"
              data-testid="voice-test-button"
            >
              Testar voz
            </button>
            {audioSrc && (
              <audio src={audioSrc} controls className="h-8" data-testid="voice-preview" />
            )}
          </div>
        </Section>

        {/* Autonomy */}
        <Section icon={GearSix} title="Autonomia">
          <div className="space-y-2">
            {AUTONOMY.map((a) => (
              <label
                key={a.id}
                className={`flex items-start gap-3 p-3 border cursor-pointer transition-colors ${
                  settings.autonomy_level === a.id
                    ? "bg-ember-950/40 border-ember-600"
                    : "bg-ink-900 border-ink-800 hover:border-ink-600"
                }`}
              >
                <input
                  type="radio"
                  checked={settings.autonomy_level === a.id}
                  onChange={() => update({ autonomy_level: a.id })}
                  className="mt-1 accent-ember-500"
                  data-testid={`autonomy-${a.id}`}
                />
                <div className="flex-1">
                  <div className="font-display font-bold text-sm">{a.id.toUpperCase()}</div>
                  <div className="font-mono text-[11px] text-ink-400">{a.label}</div>
                </div>
              </label>
            ))}
          </div>
        </Section>

        {/* Model */}
        <Section icon={Robot} title="Modelo de IA">
          <div className="bg-ink-900 border border-ink-800 p-4 font-mono text-sm">
            <div className="text-ink-400 text-xs mb-1">ATUAL</div>
            <div className="text-ember-400">{settings.default_model}</div>
          </div>
          <div className="text-xs font-mono text-ink-500">
            Powered by Emergent LLM Key. Modelos disponíveis: gemini-2.5-flash (padrão),
            gemini-2.5-pro, gpt-5-mini, claude-haiku-4-5.
          </div>
        </Section>

        {saving && (
          <div className="font-mono text-xs text-ember-500">Salvando...</div>
        )}
      </div>
    </Shell>
  );
}

function Section({ icon: Icon, title, children }) {
  return (
    <div className="border border-ink-800 bg-ink-900/50 p-5 space-y-4">
      <div className="flex items-center gap-3">
        <Icon size={18} color="#F97316" />
        <h2 className="font-display font-bold text-lg">{title}</h2>
      </div>
      {children}
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="bg-ink-900 border border-ink-800 p-4">
      <div className="overline mb-1">{label}</div>
      <div className="font-display text-3xl font-black">{value}</div>
    </div>
  );
}

function Toggle({ label, value, onChange, testid }) {
  return (
    <label className="flex items-center justify-between cursor-pointer">
      <span className="font-body text-sm text-ink-200">{label}</span>
      <button
        type="button"
        role="switch"
        aria-checked={value}
        onClick={() => onChange(!value)}
        data-testid={testid}
        className={`w-11 h-6 relative border transition-colors ${
          value ? "bg-ember-600 border-ember-600" : "bg-ink-800 border-ink-700"
        }`}
      >
        <span
          className={`absolute top-0.5 w-4 h-5 bg-ink-50 transition-transform ${
            value ? "translate-x-5" : "translate-x-0.5"
          }`}
        />
      </button>
    </label>
  );
}
