import { Check, ChevronLeft, ChevronRight, ExternalLink, MapPin, Star, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, type Photo, preview, thumb } from "../api";
import { exposure, when } from "../lib";
import { Badge, Button, Kbd } from "../ui";

interface Props {
  photoshop?: boolean;
  photos: Photo[];
  index: number;
  burst: Photo[];
  onIndex: (i: number) => void;
  onDecide: (p: Photo, d: Photo["decision"]) => void;
  onClose: () => void;
}

export function Loupe({ photoshop, photos, index, burst, onIndex, onDecide, onClose }: Props) {
  const p = photos[index];
  const [zoom, setZoom] = useState<{ x: number; y: number } | null>(null);
  const img = useRef<HTMLImageElement>(null);
  const [opened, setOpened] = useState("");

  useEffect(() => (setZoom(null), setOpened("")), [index]);
  const openPhotoshop = async () => {
    setOpened("Opening…");
    try {
      await api("api/photoshop", { method: "POST", json: { ids: [p.id] } });
      setOpened("Opened in Photoshop.");
    } catch (e) {
      setOpened((e as Error).message);
    }
  };
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const k = e.key.toLowerCase();
      if (k === "escape") onClose();
      else if (k === "arrowright") onIndex(Math.min(index + 1, photos.length - 1));
      else if (k === "arrowleft") onIndex(Math.max(index - 1, 0));
      else if (k === "p") (onDecide(p, "pick"), onIndex(Math.min(index + 1, photos.length - 1)));
      else if (k === "x") (onDecide(p, "reject"), onIndex(Math.min(index + 1, photos.length - 1)));
      else if (k === "u") onDecide(p, null);
      else if (k === "z") setZoom((z) => (z ? null : { x: 0.5, y: 0.5 }));
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [index, photos.length, p, onIndex, onDecide, onClose]);

  if (!p) return null;
  const toggleZoom = (e: React.MouseEvent<HTMLImageElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    setZoom(zoom ? null : { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height });
  };
  const scale = zoom && img.current ? Math.max(1, Math.min(p.width, 2048) / img.current.clientWidth) : 1;

  return (
    <div className="fixed inset-0 z-50 flex bg-black">
      <div className="relative flex min-w-0 flex-1 flex-col">
        <div className="relative flex min-h-0 flex-1 items-center justify-center overflow-hidden p-6">
          <img
            ref={img}
            key={p.id}
            src={preview(p.id)}
            onClick={toggleZoom}
            alt={p.alt_text ?? p.name}
            className={`fade-in max-h-full max-w-full object-contain transition-transform duration-200 ${zoom ? "cursor-zoom-out" : "cursor-zoom-in"}`}
            style={zoom ? { transform: `scale(${scale})`, transformOrigin: `${zoom.x * 100}% ${zoom.y * 100}%` } : undefined}
          />
          <button className="absolute left-4 top-1/2 rounded-full bg-white/5 p-2 text-zinc-400 hover:bg-white/10 hover:text-white" onClick={() => onIndex(Math.max(index - 1, 0))}>
            <ChevronLeft />
          </button>
          <button className="absolute right-4 top-1/2 rounded-full bg-white/5 p-2 text-zinc-400 hover:bg-white/10 hover:text-white" onClick={() => onIndex(Math.min(index + 1, photos.length - 1))}>
            <ChevronRight />
          </button>
        </div>
        {burst.length > 1 && (
          <div className="flex justify-center gap-2 border-t border-white/5 bg-panel/80 px-4 py-3">
            {burst.map((b) => {
              const i = photos.findIndex((x) => x.id === b.id);
              return (
                <button
                  key={b.id}
                  onClick={() => i >= 0 && onIndex(i)}
                  className={`relative h-16 w-24 overflow-hidden rounded-md ${b.id === p.id ? "ring-2 ring-accent" : "opacity-60 hover:opacity-100"}`}
                  title={`${b.name}: sharpness ${Math.round(b.sharpness)}`}
                >
                  <img src={thumb(b.id)} className="h-full w-full object-cover" alt="" />
                  {b.suggestion === "keep" && <Star size={12} fill="currentColor" className="absolute left-1 top-1 text-accent" />}
                  {b.decision && <span className={`absolute right-1 top-1 h-2.5 w-2.5 rounded-full ${b.decision === "pick" ? "bg-keep" : "bg-drop"}`} />}
                </button>
              );
            })}
          </div>
        )}
      </div>

      <aside className="w-80 shrink-0 overflow-y-auto border-l border-white/5 bg-panel p-5">
        <div className="mb-1 flex items-center justify-between">
          <h2 className="truncate font-medium text-white">{p.name}</h2>
          <button onClick={onClose} className="rounded-md p-1 text-zinc-500 hover:bg-raised hover:text-white">
            <X size={18} />
          </button>
        </div>
        <p className="mb-5 text-xs text-zinc-500">
          {index + 1} of {photos.length} · {when(p.taken_at)}
        </p>
        {photoshop && (
          <div className="mb-5">
            <Button onClick={openPhotoshop} className="w-full justify-center" title="Opens the original file. RAW files open in Camera Raw.">
              <ExternalLink size={15} /> Open in Photoshop
            </Button>
            {opened && <p className="mt-1.5 text-xs text-zinc-500">{opened}</p>}
          </div>
        )}

        <div className="mb-5 grid grid-cols-2 gap-2">
          <Button tone={p.decision === "pick" ? "primary" : "subtle"} onClick={() => onDecide(p, "pick")} className="justify-center">
            <Check size={15} /> Keep
          </Button>
          <Button tone={p.decision === "reject" ? "danger" : "subtle"} onClick={() => onDecide(p, "reject")} className="justify-center">
            <X size={15} /> Reject
          </Button>
        </div>

        <Section title="Suggestion">
          <div className="mb-2">
            {p.suggestion === "keep" && <Badge tone="accent">Keeper</Badge>}
            {p.suggestion === "maybe" && <Badge>Maybe</Badge>}
            {p.suggestion === "reject" && <Badge tone="drop">Reject</Badge>}
          </div>
          <ul className="space-y-1 text-sm text-zinc-300">
            {p.reasons.map((r) => (
              <li key={r}>· {r}</li>
            ))}
          </ul>
        </Section>

        <Section title="Measured">
          <Meter label="Focus" value={Math.min(1, p.sharpness / 400)} text={Math.round(p.sharpness).toString()} />
          <Meter label="Highlights clipped" value={Math.min(1, p.highlights * 10)} text={`${(p.highlights * 100).toFixed(1)} %`} warn={p.highlights > 0.04} />
          <Meter label="Shadows crushed" value={p.shadows} text={`${(p.shadows * 100).toFixed(1)} %`} warn={p.shadows > 0.45} />
          <Meter label="Brightness" value={p.brightness / 255} text={Math.round(p.brightness).toString()} />
        </Section>

        <Section title="Camera">
          <p className="text-sm text-zinc-300">{p.camera ?? "Unknown camera"}</p>
          <p className="text-sm text-zinc-400">{p.lens}</p>
          <p className="mt-1 text-sm text-zinc-400">{exposure(p)}</p>
          <p className="mt-1 text-xs text-zinc-500">
            {p.width} × {p.height}
          </p>
          {!!p.has_gps && (
            <p className="mt-2 flex items-center gap-1.5 text-xs text-zinc-500">
              <MapPin size={12} /> Has a GPS position (removed on every export)
            </p>
          )}
        </Section>

        {p.caption && (
          <Section title="Description">
            <p className="text-sm text-zinc-300">{p.caption}</p>
            <div className="mt-2 flex flex-wrap gap-1">
              {p.keywords.map((k) => (
                <Badge key={k}>{k}</Badge>
              ))}
            </div>
          </Section>
        )}

        <p className="mt-6 text-xs leading-relaxed text-zinc-500">
          <Kbd>Z</Kbd> or click: 100 % · <Kbd>P</Kbd> <Kbd>X</Kbd> <Kbd>U</Kbd> · <Kbd>Esc</Kbd> back to grid
        </p>
      </aside>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mb-5 border-t border-line pt-4">
      <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">{title}</h3>
      {children}
    </section>
  );
}

function Meter({ label, value, text, warn }: { label: string; value: number; text: string; warn?: boolean }) {
  return (
    <div className="mb-2">
      <div className="mb-1 flex justify-between text-xs">
        <span className="text-zinc-400">{label}</span>
        <span className={`tabular-nums ${warn ? "text-drop" : "text-zinc-300"}`}>{text}</span>
      </div>
      <div className="h-1 rounded-full bg-raised">
        <div className={`h-full rounded-full ${warn ? "bg-drop" : "bg-zinc-400"}`} style={{ width: `${Math.max(2, value * 100)}%` }} />
      </div>
    </div>
  );
}
