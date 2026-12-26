import { useQuery } from "@tanstack/react-query";
import { ArrowUp, Loader2, MessageCircle, RotateCcw, Square, Wrench } from "lucide-react";
import { useState } from "react";
import { api, type Status, thumb } from "../api";
import { stored } from "../store";
import { Button, Empty } from "../ui";

interface Answer {
  answer: string;
  steps: { tool: string; arguments: string }[];
  photos: number[];
  seconds: number;
}
interface Turn {
  question: string;
  answer?: Answer;
  error?: string;
}
type Row = { value: string | number; photos: number };

const STARTERS = ["Which lens do I keep most photos with?", "How many photos did I reject this year?", "Show me my best night shots"];

const chat = stored<Turn[]>("ask", []);
chat.set((turns) => turns.map((t) => (t.answer || t.error ? t : { ...t, error: "Interrupted by a reload. Ask again." })));

// Lives outside the component, so an answer still arrives if you switch views while it runs.
async function send(question: string) {
  const history = chat
    .get()
    .filter((t) => t.answer)
    .slice(-6)
    .map((t) => ({ question: t.question, answer: t.answer!.answer }));
  chat.set((t) => [...t, { question }]);
  const finish = (patch: Partial<Turn>) => chat.set((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, ...patch } : x)));
  running = new AbortController();
  try {
    finish({ answer: await api<Answer>("api/ask", { method: "POST", json: { question, history }, signal: running.signal }) });
  } catch (e) {
    finish({ error: running.signal.aborted ? "Stopped." : (e as Error).message });
  }
}

let running = new AbortController();

export function Ask({ status, onSettings }: { status: Status; onSettings: () => void }) {
  const [turns] = chat.use();
  const [q, setQ] = useState("");
  const busy = turns.some((t) => !t.answer && !t.error);
  const insights = useQuery({ queryKey: ["insights"], queryFn: () => api<Record<string, Row[]>>("api/insights") });
  const ask = (question: string) => {
    if (!question.trim() || busy) return;
    setQ("");
    send(question.trim());
  };

  return (
    <div className="flex h-full flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto px-6 py-8">
        <div className="mx-auto max-w-2xl space-y-6">
          {!turns.length && (
            <>
              <Empty icon={<MessageCircle size={28} />} title="Ask about your photos">
                The assistant counts and searches your library with fixed tools. It can't change anything, and every number comes from your data.
              </Empty>
              <Insights data={insights.data} />
            </>
          )}
          {turns.map((t, i) => (
            <div key={i} className="fade-in space-y-3">
              <p className="ml-auto w-fit max-w-[80%] rounded-2xl rounded-br-md bg-raised px-4 py-2.5 text-sm text-white">{t.question}</p>
              {!t.answer && !t.error && <Loader2 size={16} className="animate-spin text-zinc-500" />}
              {t.error && <p className="text-sm text-drop">{t.error}</p>}
              {t.answer && (
                <div className="space-y-2">
                  <p className="text-[15px] leading-relaxed text-zinc-200">{t.answer.answer}</p>
                  {!!t.answer.photos.length && (
                    <div className="flex gap-2 overflow-x-auto pb-1">
                      {t.answer.photos.map((id) => (
                        <img key={id} src={thumb(id)} className="h-20 w-28 shrink-0 rounded-md object-cover" alt="" />
                      ))}
                    </div>
                  )}
                  <p className="flex items-center gap-1.5 text-[11px] text-zinc-600">
                    <Wrench size={11} /> {t.answer.steps.map((s) => s.tool).join(" → ") || "no tools"} · {t.answer.seconds} s
                  </p>
                </div>
              )}
            </div>
          ))}
          {!!turns.length && !busy && (
            <button onClick={() => chat.set([])} className="flex items-center gap-1.5 text-xs text-zinc-500 hover:text-zinc-300">
              <RotateCcw size={12} /> New conversation
            </button>
          )}
        </div>
      </div>
      <div className="border-t border-line px-6 py-4">
        <div className="mx-auto max-w-2xl">
          {status.model.provider === "off" ? (
            <div className="flex items-center justify-between rounded-xl border border-line bg-panel px-4 py-3 text-sm text-zinc-400">
              Connect a chat model to ask questions in your own words.
              <Button tone="primary" onClick={onSettings}>
                Connect
              </Button>
            </div>
          ) : (
            <>
              {!turns.length && (
                <div className="mb-3 flex flex-wrap gap-2">
                  {STARTERS.map((s) => (
                    <button key={s} onClick={() => ask(s)} className="rounded-full border border-line px-3 py-1 text-xs text-zinc-400 hover:border-accent/50 hover:text-white">
                      {s}
                    </button>
                  ))}
                </div>
              )}
              <form className="relative" onSubmit={(e) => (e.preventDefault(), ask(q))}>
                <input
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Ask anything about your library…"
                  className="w-full rounded-xl border border-line bg-panel py-3 pl-4 pr-12 text-sm text-white outline-none placeholder:text-zinc-600 focus:border-accent/60"
                />
                {busy ? (
                  <button type="button" onClick={() => running.abort()} title="Stop" className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg bg-zinc-200 p-1.5 text-black">
                    <Square size={16} fill="currentColor" />
                  </button>
                ) : (
                  <button disabled={!q.trim()} className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg bg-accent p-1.5 text-black disabled:opacity-30">
                    <ArrowUp size={16} />
                  </button>
                )}
              </form>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function Insights({ data }: { data?: Record<string, Row[]> }) {
  if (!data || !Object.values(data).some((r) => r.length)) return null;
  const titles: Record<string, string> = { lenses: "Lenses you keep", focal_lengths: "Focal lengths", apertures: "Apertures" };
  const fmt = (k: string, v: string | number) => (k === "focal_lengths" ? `${v} mm` : k === "apertures" ? `f/${v}` : String(v));
  return (
    <div className="grid grid-cols-3 gap-3">
      {Object.entries(data).map(([k, rows]) => {
        const max = Math.max(1, ...rows.map((r) => r.photos));
        return (
          <div key={k} className="rounded-xl border border-line bg-panel p-4">
            <h4 className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">{titles[k]}</h4>
            {rows.map((r) => (
              <div key={String(r.value)} className="mb-2">
                <div className="mb-0.5 flex justify-between text-xs">
                  <span className="truncate text-zinc-300">{fmt(k, r.value)}</span>
                  <span className="tabular-nums text-zinc-500">{r.photos}</span>
                </div>
                <div className="h-1 rounded-full bg-raised">
                  <div className="h-full rounded-full bg-accent/70" style={{ width: `${(r.photos / max) * 100}%` }} />
                </div>
              </div>
            ))}
          </div>
        );
      })}
    </div>
  );
}
