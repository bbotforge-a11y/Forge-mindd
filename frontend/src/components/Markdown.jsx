import React from "react";

function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function renderInline(text) {
  // **bold**
  let out = escapeHtml(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  // `inline code`
  out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
  return out;
}

/**
 * Very small, safe-ish markdown renderer:
 * - ```lang\n...\n``` fenced code blocks
 * - paragraphs, single linebreaks
 * - **bold** and `inline`
 */
export default function Markdown({ text }) {
  const parts = [];
  const re = /```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```/g;
  let last = 0;
  let m;
  let i = 0;
  while ((m = re.exec(text || "")) !== null) {
    if (m.index > last) {
      parts.push({ type: "text", content: text.slice(last, m.index), key: i++ });
    }
    parts.push({ type: "code", lang: m[1] || "text", content: m[2], key: i++ });
    last = m.index + m[0].length;
  }
  if (last < (text || "").length) {
    parts.push({ type: "text", content: text.slice(last), key: i++ });
  }

  return (
    <div className="prose-forge">
      {parts.map((p) =>
        p.type === "code" ? (
          <div key={p.key} className="my-3">
            <div className="overline font-mono text-[10px] text-ink-500 mb-1">{p.lang}</div>
            <pre>
              <code>{p.content}</code>
            </pre>
          </div>
        ) : (
          <div
            key={p.key}
            className="whitespace-pre-wrap leading-relaxed"
            // eslint-disable-next-line react/no-danger
            dangerouslySetInnerHTML={{ __html: renderInline(p.content) }}
          />
        ),
      )}
    </div>
  );
}
