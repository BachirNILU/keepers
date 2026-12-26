import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, Download, GripVertical, Heart, Share2, Wand2, X } from "lucide-react";
import { useState } from "react";
import { api, type Folder, type Gallery, type Photo, thumb } from "../api";
import { folderName, plural, when } from "../lib";
import { stored } from "../store";
import { Badge, Button, Dialog, Empty, Field, input } from "../ui";

const storyCount = stored("story.count", 12);
const draft = stored<Photo[]>("story", []);

export function Share({ folder }: { folder: Folder | null }) {
  const qc = useQueryClient();
  const [count, setCount] = storyCount.use();
  const [story, setStory] = draft.use();
  const [drag, setDrag] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const galleries = useQuery({ queryKey: ["galleries"], queryFn: () => api<Gallery[]>("api/galleries"), refetchInterval: 5000 });

  const propose = async () => {
    const q = folder ? `&folder=${encodeURIComponent(folder.folder)}` : "";
    setStory(await api<Photo[]>(`api/story?count=${count}${q}`));
  };
  const drop = (to: number) => {
    if (drag === null) return;
    const next = [...story];
    const [moved] = next.splice(drag, 1);
    next.splice(to, 0, moved);
    setStory(next);
    setDrag(null);
  };

  return (
    <div className="h-full overflow-y-auto">
      <header className="flex flex-wrap items-center gap-4 border-b border-line px-6 py-4">
        <div>
          <h1 className="text-lg font-semibold text-white">Story & share</h1>
          <p className="text-xs text-zinc-500">The best photos without near-duplicates, in a gallery your client chooses from. Nothing is exported before they choose.</p>
        </div>
        <div className="ml-auto flex items-center gap-3">
          <label className="flex items-center gap-2 text-xs text-zinc-400">
            {count} photos
            <input type="range" min={3} max={40} value={count} onChange={(e) => setCount(+e.target.value)} className="accent-[#f5a524]" />
          </label>
          <Button tone="primary" onClick={propose}>
            <Wand2 size={15} /> Propose a story{folder ? ` from ${folderName(folder.folder)}` : ""}
          </Button>
        </div>
      </header>

      <div className="space-y-8 p-6">
        {story.length > 0 && (
          <section className="fade-in">
            <div className="mb-3 flex items-center justify-between">
              <p className="text-sm text-zinc-400">Drag to reorder, remove what doesn't fit, then share.</p>
              <Button tone="primary" onClick={() => setCreating(true)}>
                <Share2 size={15} /> Create client gallery
              </Button>
            </div>
            <div className="grid grid-cols-[repeat(auto-fill,minmax(180px,1fr))] gap-3">
              {story.map((p, i) => (
                <div
                  key={p.id}
                  draggable
                  onDragStart={() => setDrag(i)}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={() => drop(i)}
                  className={`group relative cursor-grab overflow-hidden rounded-lg border bg-panel ${drag === i ? "border-accent opacity-50" : "border-line"}`}
                >
                  <img src={thumb(p.id)} className="aspect-[3/2] w-full object-cover" alt="" />
                  <span className="absolute left-1.5 top-1.5 rounded bg-black/60 px-1.5 text-[11px] text-white">{i + 1}</span>
                  <GripVertical size={14} className="absolute right-8 top-2 text-white/70 opacity-0 group-hover:opacity-100" />
                  <button onClick={() => setStory(story.filter((x) => x.id !== p.id))} className="absolute right-1.5 top-1.5 rounded bg-black/60 p-0.5 text-white opacity-0 group-hover:opacity-100">
                    <X size={13} />
                  </button>
                  <p className="truncate px-2 py-1.5 text-[11px] text-zinc-500">{p.story_reason}</p>
                </div>
              ))}
            </div>
          </section>
        )}

        <section>
          <h2 className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Client galleries</h2>
          {!galleries.data?.length ? (
            !story.length && (
              <Empty icon={<Share2 size={28} />} title="No galleries yet">
                Propose a story, adjust it, and send your client a private link. They pick their favourites; you export only those, with the GPS position removed.
              </Empty>
            )
          ) : (
            <div className="space-y-3">
              {galleries.data.map((g) => (
                <GalleryRow key={g.id} g={g} onChange={() => qc.invalidateQueries({ queryKey: ["galleries"] })} />
              ))}
            </div>
          )}
        </section>
      </div>

      {creating && (
        <NewGallery
          photos={story}
          onClose={() => setCreating(false)}
          onCreated={() => (setCreating(false), setStory([]), qc.invalidateQueries({ queryKey: ["galleries"] }))}
        />
      )}
    </div>
  );
}

function GalleryRow({ g, onChange }: { g: Gallery; onChange: () => void }) {
  const [copied, setCopied] = useState(false);
  const [exported, setExported] = useState<string | null>(null);
  const [error, setError] = useState("");
  const link = new URL(`g/${g.token}`, document.baseURI).href;
  const picks = g.photos.filter((p) => p.client_pick).length;
  const tone = { draft: "zinc", sent: "accent", chosen: "keep", exported: "zinc" } as const;
  const label = { draft: "draft", sent: "waiting for client", chosen: `client chose ${picks}`, exported: "exported" };

  return (
    <div className="rounded-xl border border-line bg-panel p-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0">
          <p className="font-medium text-white">{g.name}</p>
          <p className="text-xs text-zinc-500">
            for {g.client} · {plural(g.photos.length, "photo")} · {when(g.created_at)}
          </p>
        </div>
        <Badge tone={tone[g.status]}>{label[g.status]}</Badge>
        <div className="ml-auto flex gap-2">
          <Button onClick={() => (navigator.clipboard?.writeText(link), setCopied(true))} title={link}>
            {copied ? <Check size={14} /> : <Copy size={14} />} {copied ? "Copied" : "Copy client link"}
          </Button>
          <a href={link} target="_blank" rel="noreferrer">
            <Button tone="ghost">Open as client</Button>
          </a>
          <Button
            tone="primary"
            disabled={g.status === "sent" || !picks}
            title={g.status === "sent" ? "Waiting for the client's choice" : "Export the chosen photos without GPS"}
            onClick={async () => {
              setError("");
              try {
                const r = await api<{ folder: string; files: string[] }>(`api/galleries/${g.id}/export`, { method: "POST", json: {} });
                setExported(`${plural(r.files.length, "photo")} saved to ${r.folder}`);
                onChange();
              } catch (e) {
                setError((e as Error).message);
              }
            }}
          >
            <Download size={14} /> Export {picks || ""}
          </Button>
        </div>
      </div>
      <div className="mt-3 flex gap-1.5 overflow-x-auto">
        {g.photos.map((p) => (
          <div key={p.id} className="relative shrink-0">
            <img src={thumb(p.id)} className={`h-14 w-20 rounded object-cover ${g.status !== "sent" && !p.client_pick ? "opacity-30" : ""}`} alt="" />
            {!!p.client_pick && <Heart size={12} fill="currentColor" className="absolute right-1 top-1 text-accent" />}
          </div>
        ))}
      </div>
      {exported && <p className="mt-2 text-xs text-keep">{exported} · GPS position removed</p>}
      {error && <p className="mt-2 text-xs text-drop">{error}</p>}
    </div>
  );
}

function NewGallery({ photos, onClose, onCreated }: { photos: Photo[]; onClose: () => void; onCreated: () => void }) {
  const [name, setName] = useState("");
  const [client, setClient] = useState("");
  const [message, setMessage] = useState("");
  return (
    <Dialog title="New client gallery" onClose={onClose}>
      <Field label="Gallery name">
        <input className={input} value={name} onChange={(e) => setName(e.target.value)} placeholder="Lofoten, September" autoFocus />
      </Field>
      <Field label="Client">
        <input className={input} value={client} onChange={(e) => setClient(e.target.value)} placeholder="Their name" />
      </Field>
      <Field label="Message" hint="Shown at the top of their gallery.">
        <textarea className={`${input} h-20 resize-none`} value={message} onChange={(e) => setMessage(e.target.value)} placeholder="Choose your favourites, I'll prepare them in full size." />
      </Field>
      <p className="mb-4 text-xs text-zinc-500">
        The client sees only these {photos.length} photos, as previews without location data, through a private link.
      </p>
      <div className="flex justify-end gap-2">
        <Button tone="ghost" onClick={onClose}>
          Cancel
        </Button>
        <Button
          tone="primary"
          disabled={!name.trim() || !client.trim()}
          onClick={async () => {
            await api("api/galleries", { method: "POST", json: { name, client, message, photo_ids: photos.map((p) => p.id) } });
            onCreated();
          }}
        >
          Create gallery
        </Button>
      </div>
    </Dialog>
  );
}
