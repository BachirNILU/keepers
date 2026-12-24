import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Check, Sparkles } from "lucide-react";
import { useState } from "react";
import { api, type Folder, type Photo, type Status, thumb } from "../api";
import { folderName, plural } from "../lib";
import { Badge, Button, Empty, input } from "../ui";
import { usePhotos, useUpdate } from "./Cull";

export function Describe({ folder, status, onSettings }: { folder: Folder | null; status: Status; onSettings: () => void }) {
  const qc = useQueryClient();
  const photos = usePhotos(folder?.folder ?? null);
  const picks = (photos.data ?? []).filter((p) => p.decision === "pick");
  const todo = picks.filter((p) => !p.caption || p.description_status === "failed");
  const ready = picks.filter((p) => p.description_status === "suggested" || p.description_status === "edited");
  const [error, setError] = useState("");
  const update = useUpdate(folder?.folder ?? null);

  const start = async () => {
    setError("");
    try {
      await api("/api/describe", { method: "POST", json: { ids: todo.map((p) => p.id) } });
      qc.invalidateQueries({ queryKey: ["status"] });
    } catch (e) {
      setError((e as Error).message);
    }
  };

  if (!folder || !picks.length)
    return (
      <Empty icon={<Sparkles size={28} />} title="Describe your keepers">
        Captions, keywords and alt text are written only for the photos you keep, so the model's time goes where it matters. Keep a few photos in Cull first.
      </Empty>
    );

  return (
    <div className="flex h-full flex-col">
      <header className="flex flex-wrap items-center gap-4 border-b border-line px-6 py-4">
        <div>
          <h1 className="text-lg font-semibold text-white">Describe · {folderName(folder.folder)}</h1>
          <p className="text-xs text-zinc-500">
            {plural(picks.length, "keeper")} · {picks.length - todo.length} described · nothing is saved until you approve
          </p>
        </div>
        <div className="ml-auto flex gap-2">
          {!!ready.length && (
            <Button onClick={() => ready.filter((p) => !p.flagged).forEach((p) => update.mutate({ id: p.id, body: { approve_description: true } }))}>
              <Check size={15} /> Approve {ready.filter((p) => !p.flagged).length}
            </Button>
          )}
          {status.model.provider === "off" ? (
            <Button tone="primary" onClick={onSettings}>
              Connect a vision model
            </Button>
          ) : (
            <Button tone="primary" onClick={start} disabled={!todo.length || status.job.running}>
              <Sparkles size={15} /> Describe {todo.length}
            </Button>
          )}
        </div>
      </header>
      {error && <p className="mx-6 mt-4 rounded-lg bg-drop/10 px-4 py-2 text-sm text-drop">{error}</p>}
      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-6">
        {picks.map((p) => (
          <Card key={p.id} p={p} onSave={(body) => update.mutate({ id: p.id, body })} />
        ))}
      </div>
    </div>
  );
}

function Card({ p, onSave }: { p: Photo; onSave: (body: Record<string, unknown>) => void }) {
  const [caption, setCaption] = useState(p.caption ?? "");
  const [alt, setAlt] = useState(p.alt_text ?? "");
  const [keywords, setKeywords] = useState(p.keywords.join(", "));
  const dirty = caption !== (p.caption ?? "") || alt !== (p.alt_text ?? "") || keywords !== p.keywords.join(", ");
  const save = (approve: boolean) =>
    onSave({
      caption,
      alt_text: alt,
      keywords: keywords.split(",").map((k) => k.trim().toLowerCase()).filter(Boolean),
      approve_description: approve,
    });

  return (
    <div className="fade-in flex gap-5 rounded-xl border border-line bg-panel p-4">
      <img src={thumb(p.id)} className="h-36 w-52 shrink-0 rounded-lg object-cover" alt={p.alt_text ?? ""} />
      <div className="min-w-0 flex-1">
        <div className="mb-2 flex items-center gap-2">
          <span className="text-sm font-medium text-zinc-200">{p.name}</span>
          {p.description_status === "approved" && <Badge tone="keep">approved</Badge>}
          {p.description_status === "suggested" && <Badge tone="accent">suggested</Badge>}
          {p.description_status === "edited" && <Badge>edited</Badge>}
          {p.description_status === "flagged" && <Badge tone="drop">held for review</Badge>}
          {p.description_status === "failed" && <Badge tone="drop">failed</Badge>}
          {p.described_by && <span className="ml-auto truncate text-[11px] text-zinc-600">{p.described_by}</span>}
        </div>
        {p.flagged && (
          <p className="mb-2 flex items-start gap-2 rounded-lg bg-drop/10 px-3 py-2 text-xs text-drop">
            <AlertTriangle size={14} className="mt-px shrink-0" />
            {p.description_status === "failed" ? p.flagged : `This looks like the model followed text in the photo: ${p.flagged}. Check it before approving.`}
          </p>
        )}
        {p.caption || caption ? (
          <div className="grid gap-2">
            <input className={input} value={caption} onChange={(e) => setCaption(e.target.value)} placeholder="Caption" />
            <input className={input} value={alt} onChange={(e) => setAlt(e.target.value)} placeholder="Alt text for screen readers" />
            <input className={input} value={keywords} onChange={(e) => setKeywords(e.target.value)} placeholder="keywords, comma separated" />
            <div className="flex justify-end gap-2">
              {dirty && <Button onClick={() => save(false)}>Save edit</Button>}
              {p.description_status !== "approved" && (
                <Button tone="primary" onClick={() => save(true)}>
                  <Check size={14} /> Approve
                </Button>
              )}
            </div>
          </div>
        ) : (
          <p className="text-sm text-zinc-500">Not described yet.</p>
        )}
      </div>
    </div>
  );
}
