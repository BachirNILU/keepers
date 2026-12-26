import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type Photo, thumb } from "../api";
import { stored } from "../store";
import { exposure, when } from "../lib";
import { Badge } from "../ui";

interface Result {
  understood: string[];
  text: string;
  results: Photo[];
  visual?: boolean;
  ms: number;
}

const EXAMPLES = ["red cabin", "85mm picks", "night sky september", "f/2 2026", "fog over water"];

const lastSearch = stored("find", "");

export function Find({ visual }: { visual: boolean }) {
  const [q, setQ] = lastSearch.use();
  const [query, setQuery] = useState(q.trim());
  useEffect(() => {
    const t = setTimeout(() => setQuery(q.trim()), 250);
    return () => clearTimeout(t);
  }, [q]);
  const found = useQuery({ queryKey: ["search", query], queryFn: () => api<Result>(`api/search?q=${encodeURIComponent(query)}`), enabled: !!query });

  return (
    <div className="flex h-full flex-col">
      <div className="border-b border-line px-6 py-5">
        <div className="relative mx-auto max-w-2xl">
          <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-zinc-500" />
          <input
            autoFocus
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Describe a photo: “fog over a fjord, 85mm, 2025”"
            className="w-full rounded-xl border border-line bg-panel py-3 pl-11 pr-4 text-[15px] text-white outline-none placeholder:text-zinc-600 focus:border-accent/60"
          />
        </div>
        <div className="mx-auto mt-3 flex max-w-2xl flex-wrap items-center gap-2 text-xs text-zinc-500">
          {found.data ? (
            <>
              <span>Understood:</span>
              {found.data.understood.map((u) => (
                <Badge key={u} tone="accent">
                  {u}
                </Badge>
              ))}
              {found.data.text && <Badge>“{found.data.text}”</Badge>}
              <span className="ml-auto">
                {found.data.results.length} found in {found.data.ms} ms
              </span>
            </>
          ) : (
            <>
              <span>Try</span>
              {EXAMPLES.map((e) => (
                <button key={e} onClick={() => setQ(e)} className="rounded-md bg-raised px-2 py-0.5 text-zinc-300 hover:text-white">
                  {e}
                </button>
              ))}
            </>
          )}
        </div>
        {!visual && (
          <p className="mx-auto mt-2 max-w-2xl text-xs text-zinc-600">
            Visual search is off: words match captions, keywords, names and gear. Install <code>keepers[search]</code> to also search by what photos look like.
          </p>
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-6">
        {found.data && !found.data.results.length && <p className="py-16 text-center text-sm text-zinc-500">No photo matches. Describing your keepers makes them findable by words.</p>}
        <div className="grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-4">
          {found.data?.results.map((p) => (
            <figure key={p.id} className="fade-in group overflow-hidden rounded-xl border border-line bg-panel">
              <img src={thumb(p.id)} loading="lazy" className="aspect-[3/2] w-full object-cover" alt={p.alt_text ?? p.name} />
              <figcaption className="space-y-1 p-3">
                <p className="truncate text-sm text-zinc-200">{p.caption ?? p.name}</p>
                <p className="truncate text-xs text-zinc-500">
                  {when(p.taken_at)} · {exposure(p)}
                </p>
                <p className="text-[11px] text-accent/80">{p.why?.join(" · ")}</p>
              </figcaption>
            </figure>
          ))}
        </div>
      </div>
    </div>
  );
}
