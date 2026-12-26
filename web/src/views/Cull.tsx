import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useVirtualizer } from "@tanstack/react-virtual";
import { Check, CircleDashed, ExternalLink, FileCheck2, FileWarning, ImagePlus, Layers, Star, Wand2, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type Folder, type Photo, thumb } from "../api";
import { type Filter, applyFilter, folderName, plural, sections, when } from "../lib";
import { Badge, Button, Dialog, Empty, Kbd } from "../ui";
import { Loupe } from "./Loupe";

const TILE = 208;
const GAP = 10;
const FILTERS: { id: Filter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "undecided", label: "To decide" },
  { id: "suggested", label: "Suggested" },
  { id: "picks", label: "Kept" },
  { id: "rejects", label: "Rejected" },
];

export function usePhotos(folder: string | null) {
  return useQuery({ queryKey: ["photos", folder], queryFn: () => api<Photo[]>(`api/photos?folder=${encodeURIComponent(folder!)}`), enabled: !!folder });
}

export function useUpdate(folder: string | null) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: Record<string, unknown> }) => api<Photo>(`api/photos/${id}`, { method: "PATCH", json: body }),
    onMutate: ({ id, body }) => {
      qc.setQueryData<Photo[]>(["photos", folder], (old) =>
        old?.map((p) =>
          p.id === id
            ? {
                ...p,
                ...body,
                decision: body.clear_decision ? null : ((body.decision as Photo["decision"]) ?? p.decision),
                description_status: body.approve_description ? "approved" : p.description_status,
              }
            : p,
        ),
      );
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ["folders"] });
      qc.invalidateQueries({ queryKey: ["photos", folder] });
    },
  });
}

export function Cull({ folder, onImport, photoshop }: { folder: Folder | null; onImport: () => void; photoshop?: boolean }) {
  const qc = useQueryClient();
  const photos = usePhotos(folder?.folder ?? null);
  const update = useUpdate(folder?.folder ?? null);
  const [filter, setFilter] = useState<Filter>("all");
  const [focus, setFocus] = useState(0);
  const [loupe, setLoupe] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [written, setWritten] = useState<number | null>(null);
  const [opening, setOpening] = useState("");
  const list = useMemo(() => applyFilter(photos.data ?? [], filter), [photos.data, filter]);
  const groups = useMemo(() => sections(list), [list]);
  const parent = useRef<HTMLDivElement>(null);
  const [cols, setCols] = useState(5);

  useEffect(() => {
    const el = parent.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setCols(Math.max(1, Math.floor((el.clientWidth - 48 + GAP) / (TILE + GAP)))));
    ro.observe(el);
    return () => ro.disconnect();
  }, [photos.isSuccess]);

  const virtual = useVirtualizer({
    count: groups.length,
    getScrollElement: () => parent.current,
    estimateSize: (i) => Math.ceil(groups[i].photos.length / cols) * (TILE * 0.72 + GAP) + (groups[i].burst ? 44 : 12),
    overscan: 4,
  });

  const decide = useCallback(
    (p: Photo | undefined, decision: Photo["decision"]) => {
      if (!p) return;
      update.mutate({ id: p.id, body: decision === null || p.decision === decision ? { clear_decision: true } : { decision } });
    },
    [update],
  );

  const move = useCallback(
    (delta: number) => {
      setFocus((f) => {
        const next = Math.min(Math.max(f + delta, 0), list.length - 1);
        requestAnimationFrame(() => document.getElementById(`tile-${list[next]?.id}`)?.scrollIntoView({ block: "nearest" }));
        if (!document.getElementById(`tile-${list[next]?.id}`)) {
          const g = groups.findIndex((s) => s.photos.some((p) => p.id === list[next]?.id));
          if (g >= 0) virtual.scrollToIndex(g, { align: "center" });
        }
        return next;
      });
    },
    [list, groups, virtual],
  );

  useEffect(() => {
    if (loupe || confirm) return;
    const key = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === "INPUT" || e.metaKey || e.ctrlKey) return;
      const p = list[focus];
      const actions: Record<string, () => void> = {
        ArrowRight: () => move(1),
        ArrowLeft: () => move(-1),
        ArrowDown: () => move(cols),
        ArrowUp: () => move(-cols),
        p: () => (decide(p, "pick"), move(1)),
        x: () => (decide(p, "reject"), move(1)),
        u: () => decide(p, null),
        Enter: () => setLoupe(true),
        z: () => setLoupe(true),
        " ": () => setLoupe(true),
      };
      const act = actions[e.key] ?? actions[e.key.toLowerCase()];
      if (act) {
        e.preventDefault();
        act();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [list, focus, cols, loupe, confirm, decide, move]);

  const accept = async () => {
    const all = photos.data ?? [];
    const keep = all.filter((p) => !p.decision && p.suggestion === "keep").map((p) => p.id);
    const drop = all.filter((p) => !p.decision && p.suggestion === "reject").map((p) => p.id);
    await api("api/photos/bulk", { method: "POST", json: { ids: keep, decision: "pick" } });
    await api("api/photos/bulk", { method: "POST", json: { ids: drop, decision: "reject" } });
    qc.invalidateQueries({ queryKey: ["photos"] });
    qc.invalidateQueries({ queryKey: ["folders"] });
  };

  if (!folder)
    return (
      <Empty icon={<ImagePlus size={28} />} title="Bring in a shoot">
        Point Keepers at a folder or memory card. It finds the sharp, well-exposed frames and groups bursts, without changing a single file.
        <div className="mt-6">
          <Button tone="primary" onClick={onImport}>
            <ImagePlus size={16} /> Import photos
          </Button>
        </div>
      </Empty>
    );

  const all = photos.data ?? [];
  const decided = all.filter((p) => p.decision).length;
  const suggestedOpen = all.filter((p) => !p.decision && (p.suggestion === "keep" || p.suggestion === "reject")).length;
  const current = list[focus];
  const kept = all.filter((p) => p.decision === "pick");
  const openKept = async () => {
    setOpening("Opening…");
    try {
      const r = await api<{ opened: number }>("api/photoshop", { method: "POST", json: { ids: kept.slice(0, 50).map((p) => p.id) } });
      setOpening(`Opened ${plural(r.opened, "photo")} in Photoshop.`);
    } catch (e) {
      setOpening((e as Error).message);
    }
    setTimeout(() => setOpening(""), 5000);
  };

  return (
    <div className="flex h-full flex-col">
      <header className="flex flex-wrap items-center gap-x-6 gap-y-3 border-b border-line px-6 py-4">
        <div className="min-w-0">
          <h1 className="truncate text-lg font-semibold text-white">{folderName(folder.folder)}</h1>
          <p className="text-xs text-zinc-500">
            {plural(folder.photos, "photo")} · {when(folder.first)} · {decided} decided
          </p>
        </div>
        <div className="flex rounded-lg bg-raised p-0.5">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              onClick={() => (setFilter(f.id), setFocus(0))}
              className={`rounded-md px-3 py-1 text-xs transition ${filter === f.id ? "bg-line text-white" : "text-zinc-400 hover:text-zinc-200"}`}
            >
              {f.label}
            </button>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-2">
          {opening && <span className="text-xs text-zinc-500">{opening}</span>}
          {photoshop && (
            <Button onClick={openKept} disabled={!kept.length} title={kept.length > 50 ? "Opens the first 50 kept photos" : "Opens the original files. RAW files open together in Camera Raw."}>
              <ExternalLink size={15} /> Open {kept.length || ""} kept in Photoshop
            </Button>
          )}
          <Button onClick={accept} disabled={!suggestedOpen} title="Keep the suggested keepers, reject the suggested rejects. You can change any of them.">
            <Wand2 size={15} /> Accept {suggestedOpen} suggestions
          </Button>
          <Button tone="primary" onClick={() => setConfirm(true)} disabled={!decided}>
            <FileCheck2 size={15} /> Save to files
          </Button>
        </div>
      </header>

      <div ref={parent} className="min-h-0 flex-1 overflow-y-auto px-6 pt-4">
        {!list.length && photos.isSuccess && <p className="py-20 text-center text-sm text-zinc-500">Nothing here with this filter.</p>}
        <div style={{ height: virtual.getTotalSize(), position: "relative" }}>
          {virtual.getVirtualItems().map((row) => {
            const g = groups[row.index];
            return (
              <div
                key={g.key}
                data-index={row.index}
                ref={virtual.measureElement}
                style={{ position: "absolute", top: 0, left: 0, width: "100%", transform: `translateY(${row.start}px)` }}
              >
                {g.burst && (
                  <div className="mb-2 mt-1 flex items-center gap-2 text-xs text-zinc-500">
                    <Layers size={13} /> Burst of {g.photos.length} · {when(g.photos[0].taken_at)}
                  </div>
                )}
                <div className={`mb-3 flex flex-wrap gap-[10px] ${g.burst ? "rounded-xl bg-panel/60 p-2.5 ring-1 ring-line" : ""}`}>
                  {g.photos.map((p) => {
                    const idx = list.indexOf(p);
                    return (
                      <Tile
                        key={p.id}
                        p={p}
                        focused={idx === focus}
                        onClick={() => setFocus(idx)}
                        onOpen={() => (setFocus(idx), setLoupe(true))}
                        onDecide={(d) => (setFocus(idx), decide(p, d))}
                      />
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
        <div className="h-20" />
      </div>

      <footer className="flex items-center gap-5 whitespace-nowrap border-t border-line px-6 py-2.5 text-xs text-zinc-500">
        <span>Hover a photo for ✓ / ✗, or</span>
        <span>
          <Kbd>P</Kbd> keep
        </span>
        <span>
          <Kbd>X</Kbd> reject
        </span>
        <span>
          <Kbd>U</Kbd> undo
        </span>
        <span>
          <Kbd>←→↑↓</Kbd> move
        </span>
        <span>
          <Kbd>Enter</Kbd> view large, <Kbd>Z</Kbd> 100 %
        </span>
        <span className="ml-auto">Originals are never changed.</span>
      </footer>

      {loupe && current && (
        <Loupe
          photoshop={photoshop}
          photos={list}
          index={focus}
          burst={(photos.data ?? []).filter((p) => p.burst === current.burst && current.burst_size > 1)}
          onIndex={setFocus}
          onDecide={decide}
          onClose={() => setLoupe(false)}
        />
      )}
      {confirm && (
        <Dialog title="Save your decisions" onClose={() => (setConfirm(false), setWritten(null))}>
          {written === null ? (
            <>
              <p className="mb-4 text-sm leading-relaxed text-zinc-400">
                Keepers will write ratings (rejects as −1) and any approved captions and keywords to <b className="text-zinc-200">XMP sidecar files</b> next to
                your photos. Lightroom, Capture One, darktable and Bridge read them. Your original files stay untouched.
              </p>
              <div className="flex justify-end gap-2">
                <Button tone="ghost" onClick={() => setConfirm(false)}>
                  Cancel
                </Button>
                <Button
                  tone="primary"
                  onClick={async () => {
                    const r = await api<{ written: number }>("api/xmp", { method: "POST", json: { folder: folder.folder } });
                    setWritten(r.written);
                    qc.invalidateQueries({ queryKey: ["photos"] });
                  }}
                >
                  Write {plural(decided, "sidecar")}
                </Button>
              </div>
            </>
          ) : (
            <div className="flex items-center gap-3 text-sm text-zinc-300">
              <Check className="text-keep" /> Saved {plural(written, "sidecar file")}. Open the folder in your editor to continue.
            </div>
          )}
        </Dialog>
      )}
    </div>
  );
}

interface TileProps {
  p: Photo;
  focused: boolean;
  onClick: () => void;
  onOpen: () => void;
  onDecide: (d: Photo["decision"]) => void;
}

function Tile({ p, focused, onClick, onOpen, onDecide }: TileProps) {
  const dim = p.decision === "reject" ? "opacity-35" : "";
  const choice = (d: "pick" | "reject", label: string, icon: React.ReactNode, on: string) => (
    <button
      onClick={(e) => (e.stopPropagation(), onDecide(d))}
      title={p.decision === d ? "Undo" : label}
      aria-label={label}
      className={`rounded-full p-1.5 backdrop-blur transition ${p.decision === d ? on : "bg-black/60 text-white hover:bg-black/80"}`}
    >
      {icon}
    </button>
  );
  return (
    <div
      id={`tile-${p.id}`}
      onClick={onClick}
      onDoubleClick={onOpen}
      className={`group relative cursor-pointer overflow-hidden rounded-lg bg-raised transition ${
        focused ? "ring-2 ring-accent ring-offset-2 ring-offset-ink" : "ring-1 ring-line hover:ring-zinc-600"
      }`}
      style={{ width: TILE, height: TILE * 0.68 }}
      title={p.reasons.join("\n")}
    >
      {p.suggestion === "error" ? (
        <div className="flex h-full flex-col items-center justify-center gap-1.5 px-4 text-center text-xs text-zinc-400">
          <FileWarning size={22} className="text-drop" />
          <span className="text-zinc-200">Couldn't read this file</span>
          <span className="line-clamp-2 text-[11px] text-zinc-500">{unreadable(p.reasons[0])}</span>
        </div>
      ) : (
        <img src={thumb(p.id)} loading="lazy" decoding="async" className={`h-full w-full object-cover transition ${dim}`} alt={p.alt_text ?? p.name} />
      )}
      <div className="absolute left-1.5 top-1.5 flex gap-1">
        {p.suggestion === "keep" && (
          <span className="rounded-md bg-black/60 p-1 text-accent backdrop-blur" title={p.reasons[0]}>
            <Star size={12} fill="currentColor" />
          </span>
        )}
        {p.suggestion === "reject" && (
          <span className="rounded-md bg-black/60 px-1.5 py-0.5 text-[10px] text-drop backdrop-blur">{shortReason(p.reasons[0])}</span>
        )}
        {p.suggestion === "maybe" && (
          <span className="rounded-md bg-black/60 p-1 text-zinc-400 backdrop-blur" title={p.reasons.join("; ")}>
            <CircleDashed size={12} />
          </span>
        )}
      </div>
      {p.decision && (
        <div className={`absolute right-1.5 top-1.5 rounded-full p-1 ${p.decision === "pick" ? "bg-keep text-black" : "bg-drop text-black"}`}>
          {p.decision === "pick" ? <Check size={12} strokeWidth={3} /> : <X size={12} strokeWidth={3} />}
        </div>
      )}
      <div
        className={`absolute inset-x-0 bottom-0 flex items-center gap-1.5 bg-gradient-to-t from-black/85 to-transparent px-2 pb-1.5 pt-6 text-[11px] text-zinc-300 transition ${
          focused ? "opacity-100" : "opacity-0 group-hover:opacity-100"
        }`}
      >
        {choice("pick", "Keep (P)", <Check size={13} strokeWidth={3} />, "bg-keep text-black")}
        {choice("reject", "Reject (X)", <X size={13} strokeWidth={3} />, "bg-drop text-black")}
        <span className="ml-1 truncate">{p.name}</span>
        {p.xmp_written_at && <Badge tone="keep">saved</Badge>}
      </div>
    </div>
  );
}

function unreadable(reason = "") {
  if (reason.includes("rawpy")) return 'RAW support is missing. Reinstall with keepers[all], then open the folder again.';
  return "Open the folder again to retry. " + reason.replace("could not read: ", "").replace(/^b'(.*)'$/, "$1");
}

function shortReason(r?: string) {
  if (!r) return "reject";
  if (r.startsWith("out of focus")) return "soft";
  if (r.includes("highlights")) return "blown";
  if (r.includes("shadows")) return "dark";
  if (r.includes("duplicate")) return "duplicate";
  return "reject";
}
