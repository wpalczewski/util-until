"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { listMatches, type MatchOut, uploadDemo } from "@/lib/api";

const STATUS_COLORS: Record<MatchOut["status"], string> = {
  uploaded: "bg-zinc-700 text-zinc-200",
  parsing: "bg-amber-900/70 text-amber-200",
  done: "bg-emerald-900/70 text-emerald-200",
  failed: "bg-red-900/70 text-red-200",
};

export default function HomePage() {
  const [matches, setMatches] = useState<MatchOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const data = await listMatches();
      setMatches(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load matches");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    listMatches()
      .then((data) => {
        if (!active) return;
        setMatches(data);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load matches");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Poll while any match is still being processed by the parser worker.
  useEffect(() => {
    const hasPending = matches.some((m) => m.status === "uploaded" || m.status === "parsing");
    if (!hasPending) return;
    const id = setInterval(() => void refresh(), 3000);
    return () => clearInterval(id);
  }, [matches, refresh]);

  async function handleUpload(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const input = form.elements.namedItem("demo") as HTMLInputElement | null;
    const file = input?.files?.[0];
    if (!file) return;

    setUploading(true);
    setError(null);
    try {
      await uploadDemo(file);
      form.reset();
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  return (
    <main className="mx-auto max-w-4xl px-6 py-10 text-zinc-100">
      <h1 className="text-2xl font-semibold tracking-tight">CS2 Utility Lab</h1>
      <p className="mt-1 text-sm text-zinc-400">
        Upload a <code className="text-zinc-200">.dem</code> file (de_mirage) to inspect rounds,
        grenades, kills and player positions.
      </p>

      <form
        onSubmit={handleUpload}
        className="mt-6 flex flex-wrap items-center gap-3 rounded-lg border border-zinc-800 bg-zinc-900/60 p-4"
      >
        <input
          name="demo"
          type="file"
          accept=".dem"
          required
          className="text-sm text-zinc-300 file:mr-3 file:rounded file:border-0 file:bg-zinc-800 file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-zinc-100 hover:file:bg-zinc-700"
        />
        <button
          type="submit"
          disabled={uploading}
          className="rounded bg-amber-500 px-4 py-1.5 text-sm font-medium text-zinc-950 hover:bg-amber-400 disabled:opacity-50"
        >
          {uploading ? "Uploading..." : "Upload demo"}
        </button>
      </form>

      {error && (
        <p className="mt-4 rounded border border-red-800 bg-red-950/60 px-3 py-2 text-sm text-red-200">
          {error}
        </p>
      )}

      <section className="mt-8">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-medium">Matches</h2>
          <button
            type="button"
            onClick={() => void refresh()}
            className="text-xs text-zinc-400 hover:text-zinc-200"
          >
            Refresh
          </button>
        </div>

        {loading ? (
          <p className="mt-4 text-sm text-zinc-400">Loading...</p>
        ) : matches.length === 0 ? (
          <p className="mt-4 text-sm text-zinc-400">No matches uploaded yet.</p>
        ) : (
          <ul className="mt-3 divide-y divide-zinc-800 rounded-lg border border-zinc-800 bg-zinc-900/40">
            {matches.map((m) => (
              <li key={m.id} className="flex items-center justify-between gap-4 px-4 py-3">
                <div className="min-w-0">
                  <div className="truncate font-medium text-zinc-100">{m.filename}</div>
                  <div className="text-xs text-zinc-400">
                    {(m.size_bytes / (1024 * 1024)).toFixed(1)} MB ·{" "}
                    {new Date(m.created_at).toLocaleString()}
                  </div>
                  {m.error && <div className="mt-1 text-xs text-red-400">{m.error}</div>}
                </div>
                <div className="flex items-center gap-3">
                  <span
                    className={`rounded px-2 py-0.5 text-xs font-medium ${STATUS_COLORS[m.status]}`}
                  >
                    {m.status}
                  </span>
                  {m.status === "done" && (
                    <Link
                      href={`/matches/${m.id}`}
                      className="rounded bg-zinc-800 px-3 py-1 text-xs font-medium text-zinc-100 hover:bg-zinc-700"
                    >
                      Open radar
                    </Link>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
