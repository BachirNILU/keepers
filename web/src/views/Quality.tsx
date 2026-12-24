import { useQuery } from "@tanstack/react-query";
import { BarChart3 } from "lucide-react";
import { api } from "../api";
import { when } from "../lib";
import { Empty } from "../ui";

interface QualityData {
  agreement: {
    decisions: number;
    agreement: number | null;
    precision: number | null;
    recall: number | null;
    kappa: number | null;
    enough: boolean;
    confusion: { both_keep: number; suggested_only: number; you_only: number; both_drop: number };
  };
  usage: { task: string; model: string; calls: number; input_tokens: number; output_tokens: number; seconds: number }[];
  imports: { folder: string; found: number; analysed: number; seconds: Record<string, number> }[];
}
interface Event {
  id: number;
  at: string;
  actor: string;
  action: string;
  detail: string;
}

const pct = (x: number | null) => (x === null ? "–" : `${Math.round(x * 100)} %`);

export function QualityView() {
  const q = useQuery({ queryKey: ["quality"], queryFn: () => api<QualityData>("/api/quality") });
  const events = useQuery({ queryKey: ["events"], queryFn: () => api<Event[]>("/api/events") });
  if (!q.data) return null;
  const a = q.data.agreement;
  return (
    <div className="h-full overflow-y-auto p-6">
      <h1 className="mb-1 text-lg font-semibold text-white">Quality</h1>
      <p className="mb-6 text-sm text-zinc-500">Measured on your own decisions, never claimed.</p>

      {!a.decisions ? (
        <Empty icon={<BarChart3 size={28} />} title="Nothing to measure yet">
          Keep and reject photos yourself in Cull (P and X). Keepers then shows how often its suggestions agree with you. Suggestions accepted in bulk are not counted: they would agree with themselves.
        </Empty>
      ) : (
        <section className="mb-8">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Agreement with you" value={pct(a.agreement)} hint={`on ${a.decisions} decisions you made yourself`} />
            <Stat label="Cohen's kappa" value={a.kappa?.toFixed(2) ?? "–"} hint="agreement beyond chance; 1 is perfect" />
            <Stat label="Suggested keepers you kept" value={pct(a.precision)} hint="precision" />
            <Stat label="Your keepers it suggested" value={pct(a.recall)} hint="recall" />
          </div>
          {!a.enough && <p className="mt-3 text-xs text-zinc-500">Decide at least 20 photos for these numbers to mean much.</p>}
          <div className="mt-4 grid max-w-md grid-cols-[auto_1fr_1fr] gap-px overflow-hidden rounded-lg border border-line bg-line text-sm">
            <div className="bg-panel p-2" />
            <div className="bg-panel p-2 text-center text-xs text-zinc-500">You kept</div>
            <div className="bg-panel p-2 text-center text-xs text-zinc-500">You rejected</div>
            <div className="bg-panel p-2 text-xs text-zinc-500">Suggested keep</div>
            <Cell n={a.confusion.both_keep} good />
            <Cell n={a.confusion.suggested_only} />
            <div className="bg-panel p-2 text-xs text-zinc-500">Not suggested</div>
            <Cell n={a.confusion.you_only} />
            <Cell n={a.confusion.both_drop} good />
          </div>
        </section>
      )}

      <section className="mb-8">
        <h2 className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Imports</h2>
        <table className="w-full text-sm">
          <tbody>
            {q.data.imports.map((i, n) => (
              <tr key={n} className="border-b border-line">
                <td className="py-2 text-zinc-300">{i.folder.split("/").pop()}</td>
                <td className="py-2 text-zinc-500">
                  {i.analysed} of {i.found} analysed
                </td>
                <td className="py-2 text-right tabular-nums text-zinc-500">
                  {Object.entries(i.seconds)
                    .map(([k, v]) => `${k.replaceAll("_", " ")} ${v} s`)
                    .join(" · ")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {!!q.data.usage.length && (
        <section className="mb-8">
          <h2 className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Model usage</h2>
          <table className="w-full text-sm">
            <tbody>
              {q.data.usage.map((u) => (
                <tr key={u.task + u.model} className="border-b border-line">
                  <td className="py-2 text-zinc-300">{u.task}</td>
                  <td className="py-2 text-zinc-500">{u.model}</td>
                  <td className="py-2 text-right tabular-nums text-zinc-500">
                    {u.calls} photos · {Math.round(u.input_tokens / u.calls)} in / {Math.round(u.output_tokens / u.calls)} out tokens per photo · {u.seconds} s each
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      <section>
        <h2 className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Activity</h2>
        <div className="space-y-1 font-mono text-xs">
          {events.data?.slice(0, 60).map((e) => (
            <div key={e.id} className="flex gap-3 text-zinc-500">
              <span className="shrink-0 text-zinc-600">{when(e.at)}</span>
              <span className="shrink-0 text-zinc-400">{e.actor}</span>
              <span className="shrink-0 text-accent/80">{e.action}</span>
              <span className="truncate">{e.detail}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function Stat({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="rounded-xl border border-line bg-panel p-4">
      <p className="text-xs text-zinc-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums text-white">{value}</p>
      <p className="mt-1 text-[11px] text-zinc-600">{hint}</p>
    </div>
  );
}

function Cell({ n, good }: { n: number; good?: boolean }) {
  return <div className={`bg-panel p-2 text-center tabular-nums ${good ? "text-keep" : "text-zinc-400"}`}>{n}</div>;
}
