import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Aperture, BarChart3, FolderOpen, Images, Loader2, MessageCircle, Search, Settings2, Share2, Sparkles, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { stored } from "./store";
import { ApiError, api, type Folder, type Status } from "./api";
import { folderName, plural } from "./lib";
import { Button, Dialog } from "./ui";
import { Ask } from "./views/Ask";
import { Cull } from "./views/Cull";
import { Describe } from "./views/Describe";
import { Find } from "./views/Find";
import { ImportDialog } from "./views/ImportDialog";
import { QualityView } from "./views/Quality";
import { SettingsDialog } from "./views/Settings";
import { Share } from "./views/Share";

const VIEWS = [
  { id: "cull", label: "Cull", icon: Images, hint: "Pick the keepers" },
  { id: "describe", label: "Describe", icon: Sparkles, hint: "Captions and keywords" },
  { id: "find", label: "Find", icon: Search, hint: "Search everything" },
  { id: "ask", label: "Ask", icon: MessageCircle, hint: "Questions about your photos" },
  { id: "share", label: "Story & share", icon: Share2, hint: "Client galleries" },
  { id: "quality", label: "Quality", icon: BarChart3, hint: "How well it agrees with you" },
] as const;
export type View = (typeof VIEWS)[number]["id"];

const currentView = stored<View>("view", "cull");
const currentFolder = stored<string | null>("folder", null);

export function App() {
  const qc = useQueryClient();
  const [view, setView] = currentView.use();
  const [folder, setFolder] = currentFolder.use();
  const [importing, setImporting] = useState(false);
  const [settings, setSettings] = useState(false);
  const [removing, setRemoving] = useState<Folder | null>(null);
  const status = useQuery({
    queryKey: ["status"],
    queryFn: () => api<Status>("api/status"),
    refetchInterval: (q) => (q.state.data?.job.running ? 700 : 15000),
    retry: false,
  });
  const folders = useQuery({ queryKey: ["folders"], queryFn: () => api<Folder[]>("api/folders"), enabled: status.isSuccess });
  const running = status.data?.job.running;

  useEffect(() => {
    if (running === false) {
      qc.invalidateQueries({ queryKey: ["folders"] });
      qc.invalidateQueries({ queryKey: ["photos"] });
      const result = status.data?.job.result as { folder?: string } | undefined;
      if (result?.folder) setFolder(result.folder);
    }
  }, [running, qc, status.data?.job.result]);

  useEffect(() => {
    if (!folder && folders.data?.length) setFolder(folders.data[0].folder);
  }, [folder, folders.data]);

  if (status.error instanceof ApiError && status.error.status === 401) return <SignIn />;
  if (!status.data) return <Splash />;

  const current = folders.data?.find((f) => f.folder === folder) ?? null;
  return (
    <div className="flex h-full">
      <aside className="flex w-60 shrink-0 flex-col border-r border-line bg-panel">
        <div className="flex items-center gap-2.5 px-5 pb-4 pt-5">
          <img src="logo.svg" className="h-7 w-7" alt="" />
          <span className="text-[17px] font-semibold tracking-tight text-white">Keepers</span>
        </div>
        <nav className="space-y-0.5 px-3">
          {VIEWS.map((v) => (
            <button
              key={v.id}
              onClick={() => setView(v.id)}
              title={v.hint}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${
                view === v.id ? "bg-raised text-white" : "text-zinc-400 hover:bg-raised/60 hover:text-zinc-200"
              }`}
            >
              <v.icon size={17} className={view === v.id ? "text-accent" : ""} />
              {v.label}
            </button>
          ))}
        </nav>
        <div className="mt-6 flex items-center justify-between px-5 pb-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Shoots</span>
          <button className="text-zinc-500 hover:text-accent" onClick={() => setImporting(true)} title="Import a folder">
            <FolderOpen size={16} />
          </button>
        </div>
        <div className="min-h-0 flex-1 space-y-0.5 overflow-y-auto px-3">
          {folders.data?.map((f) => (
            <div key={f.folder} className="group relative">
              <button
                onClick={() => setFolder(f.folder)}
                className={`block w-full rounded-lg px-3 py-2 pr-8 text-left transition ${
                  f.folder === folder ? "bg-raised" : "hover:bg-raised/60"
                }`}
                title={f.folder}
              >
                <div className="truncate text-sm text-zinc-200">{folderName(f.folder)}</div>
                <div className="mt-0.5 text-xs text-zinc-500">
                  {plural(f.photos, "photo")} · <span className="text-keep">{f.picks ?? 0}</span> kept
                </div>
              </button>
              <button
                onClick={() => setRemoving(f)}
                className="absolute right-2 top-2.5 rounded p-1 text-zinc-500 opacity-0 transition hover:bg-line hover:text-drop group-hover:opacity-100"
                title="Remove this shoot from Keepers"
                aria-label={`Remove ${folderName(f.folder)}`}
              >
                <Trash2 size={14} />
              </button>
            </div>
          ))}
          {!folders.data?.length && (
            <button onClick={() => setImporting(true)} className="w-full rounded-lg border border-dashed border-line px-3 py-4 text-sm text-zinc-500 hover:border-accent/50 hover:text-zinc-300">
              Import your first shoot
            </button>
          )}
        </div>
        <div className="border-t border-line p-3">
          <button onClick={() => setSettings(true)} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-zinc-400 hover:bg-raised hover:text-white">
            <Settings2 size={16} />
            <span className="flex-1 text-left">Settings</span>
            <span className={`h-2 w-2 rounded-full ${status.data.model.provider === "off" ? "bg-zinc-600" : "bg-keep"}`} title={status.data.model.provider === "off" ? "No model connected" : "Model connected"} />
          </button>
        </div>
      </aside>

      <main className="relative min-w-0 flex-1">
        {view === "cull" && <Cull folder={current} onImport={() => setImporting(true)} photoshop={status.data.photoshop} />}
        {view === "describe" && <Describe folder={current} status={status.data} onSettings={() => setSettings(true)} />}
        {view === "find" && <Find visual={status.data.visual_search} />}
        {view === "ask" && <Ask status={status.data} onSettings={() => setSettings(true)} />}
        {view === "share" && <Share folder={current} />}
        {view === "quality" && <QualityView />}
        {running && <JobBar job={status.data.job} />}
      </main>

      {importing && <ImportDialog onClose={() => setImporting(false)} />}
      {settings && <SettingsDialog status={status.data} onClose={() => setSettings(false)} />}
      {removing && (
        <RemoveShoot
          shoot={removing}
          onClose={() => setRemoving(null)}
          onRemoved={() => {
            if (removing.folder === folder) setFolder(null);
            setRemoving(null);
            qc.invalidateQueries();
          }}
        />
      )}
    </div>
  );
}

function JobBar({ job }: { job: Status["job"] }) {
  const pct = job.total ? Math.round(((job.done ?? 0) / job.total) * 100) : 0;
  return (
    <div className="fade-in absolute bottom-5 left-1/2 z-40 w-[420px] -translate-x-1/2 rounded-xl border border-line bg-panel/95 p-4 shadow-2xl backdrop-blur">
      <div className="mb-2 flex items-center gap-2 text-sm text-zinc-200">
        <Loader2 size={15} className="animate-spin text-accent" />
        <span className="flex-1 capitalize">{job.stage}</span>
        <span className="tabular-nums text-zinc-500">{job.total ? `${job.done}/${job.total}` : ""}</span>
        <button
          onClick={() => api("api/job/cancel", { method: "POST" })}
          disabled={job.cancel}
          className="rounded-md px-2 py-0.5 text-xs text-zinc-400 hover:bg-raised hover:text-white disabled:opacity-50"
        >
          {job.cancel ? "Stopping…" : "Cancel"}
        </button>
      </div>
      {job.cancel && job.kind === "import" && <p className="mb-2 text-xs text-zinc-500">Photos already read are kept. Import the folder again to continue.</p>}
      <div className="h-1.5 overflow-hidden rounded-full bg-raised">
        <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function RemoveShoot({ shoot, onClose, onRemoved }: { shoot: Folder; onClose: () => void; onRemoved: () => void }) {
  const [error, setError] = useState("");
  const remove = async () => {
    try {
      await api(`api/folders?folder=${encodeURIComponent(shoot.folder)}`, { method: "DELETE" });
      onRemoved();
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <Dialog title={`Remove ${folderName(shoot.folder)}?`} onClose={onClose}>
      <p className="mb-2 text-sm text-zinc-300">
        Keepers forgets this shoot: {plural(shoot.photos, "photo")}, your decisions, captions and previews.
      </p>
      <p className="mb-5 text-sm text-zinc-400">
        Your photos in <code className="text-zinc-300">{shoot.folder}</code> are not touched, nor any XMP files you saved. You can import the folder again
        later.
      </p>
      {error && <p className="mb-3 text-sm text-drop">{error}</p>}
      <div className="flex justify-end gap-2">
        <Button onClick={onClose}>Cancel</Button>
        <Button tone="danger" onClick={remove}>
          Remove from Keepers
        </Button>
      </div>
    </Dialog>
  );
}

function SignIn() {
  return (
    <div className="flex h-full items-center justify-center p-8">
      <div className="max-w-sm text-center">
        <Aperture size={40} className="mx-auto mb-5 text-accent" />
        <h1 className="mb-2 text-xl font-semibold text-white">Sign in to Keepers</h1>
        <p className="text-sm leading-relaxed text-zinc-400">
          For your privacy, Keepers only opens with its sign-in link. Run <code className="text-zinc-200">keepers link</code> in a terminal and
          open it. You stay signed in for 30 days.
        </p>
      </div>
    </div>
  );
}

function Splash() {
  return (
    <div className="flex h-full items-center justify-center">
      <Loader2 className="animate-spin text-zinc-600" />
    </div>
  );
}
