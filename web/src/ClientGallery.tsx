import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Heart, Loader2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { api, FRESH, type Gallery } from "./api";
import { plural } from "./lib";
import { Button } from "./ui";

export function ClientGallery({ token }: { token: string }) {
  const qc = useQueryClient();
  const url = `api/client/${token}`;
  const g = useQuery({ queryKey: ["client", token], queryFn: () => api<Gallery>(url), retry: false });
  const [picks, setPicks] = useState<Set<number>>(new Set());
  const [open, setOpen] = useState<number | null>(null);
  const [sent, setSent] = useState(false);

  useEffect(() => {
    if (g.data) setPicks(new Set(g.data.photos.filter((p) => p.client_pick).map((p) => p.id)));
  }, [g.data]);

  if (g.error) return <p className="p-16 text-center text-zinc-400">{(g.error as Error).message}</p>;
  if (!g.data)
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="animate-spin text-zinc-600" />
      </div>
    );

  const toggle = (id: number) => {
    const next = new Set(picks);
    next.has(id) ? next.delete(id) : next.add(id);
    setPicks(next);
    setSent(false);
  };
  const locked = g.data.status === "exported";
  const photos = g.data.photos;

  return (
    <div className="min-h-full bg-ink">
      <header className="mx-auto max-w-6xl px-6 pb-8 pt-14 text-center">
        <p className="mb-2 text-xs uppercase tracking-[0.2em] text-accent">A gallery for {g.data.client}</p>
        <h1 className="text-3xl font-light tracking-tight text-white">{g.data.name}</h1>
        {g.data.message && <p className="mx-auto mt-4 max-w-xl text-zinc-400">{g.data.message}</p>}
        <p className="mt-4 text-sm text-zinc-500">Tap the heart on the photos you'd like. Your photographer receives your choice.</p>
      </header>
      <main className="mx-auto max-w-6xl columns-1 gap-4 px-6 pb-32 sm:columns-2 lg:columns-3">
        {photos.map((p) => (
          <figure key={p.id} className="group relative mb-4 break-inside-avoid overflow-hidden rounded-lg">
            <img src={`${url}/photos/${p.id}${FRESH}`} loading="lazy" onClick={() => setOpen(p.id)} className="w-full cursor-zoom-in" alt={p.alt_text ?? ""} />
            <button
              disabled={locked}
              onClick={() => toggle(p.id)}
              className={`absolute bottom-3 right-3 rounded-full p-2.5 ring-1 ring-white/25 backdrop-blur transition ${picks.has(p.id) ? "bg-accent text-black" : "bg-black/50 text-white hover:bg-black/70"}`}
              aria-label="Choose this photo"
            >
              <Heart size={18} fill={picks.has(p.id) ? "currentColor" : "none"} />
            </button>
          </figure>
        ))}
      </main>
      <div className="fixed inset-x-0 bottom-0 border-t border-line bg-panel/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-4 px-6 py-4">
          <span className="text-sm text-zinc-300">
            {plural(picks.size, "photo")} chosen of {photos.length}
          </span>
          {sent && (
            <span className="flex items-center gap-1.5 text-sm text-keep">
              <Check size={15} /> Sent. Thank you!
            </span>
          )}
          <Button
            tone="primary"
            className="ml-auto"
            disabled={locked || !picks.size}
            onClick={async () => {
              await api(`${url}/picks`, { method: "POST", json: { photo_ids: [...picks] } });
              setSent(true);
              qc.invalidateQueries({ queryKey: ["client", token] });
            }}
          >
            {locked ? "Delivered" : "Send my choice"}
          </Button>
        </div>
      </div>
      {open !== null && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/95 p-6" onClick={() => setOpen(null)}>
          <img src={`${url}/photos/${open}${FRESH}`} className="max-h-full max-w-full object-contain" alt="" />
          <button className="absolute right-5 top-5 text-zinc-400 hover:text-white">
            <X />
          </button>
        </div>
      )}
    </div>
  );
}
