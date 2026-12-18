"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { MirageRadar } from "@/components/MirageRadar";
import {
  getRoundDetail,
  listRounds,
  type RoundDetailOut,
  type RoundSummary,
} from "@/lib/api";
import {
  buildRoundSideMap,
  filterGrenades,
  formatRoundTime,
  playersAtTick,
  type SideFilter,
  uniqueTicks,
} from "@/lib/radar";

const ALL_GRENADE_TYPES = ["smoke", "flash", "he", "molotov", "incendiary"] as const;

export function MatchRadarClient({ matchId }: { matchId: string }) {
  const [rounds, setRounds] = useState<RoundSummary[]>([]);
  const [selectedRound, setSelectedRound] = useState<number | null>(null);
  const [detail, setDetail] = useState<RoundDetailOut | null>(null);
  const [selectedTick, setSelectedTick] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const [sideFilter, setSideFilter] = useState<SideFilter>("ALL");
  const [enabledTypes, setEnabledTypes] = useState<Set<string>>(
    () => new Set(ALL_GRENADE_TYPES),
  );
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    listRounds(matchId)
      .then((data) => {
        if (!active) return;
        setRounds(data);
        if (data.length > 0) {
          setSelectedRound(data[0].round);
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load rounds");
      });
    return () => {
      active = false;
    };
  }, [matchId]);

  useEffect(() => {
    if (selectedRound === null) return;
    let active = true;
    getRoundDetail(matchId, selectedRound)
      .then((data) => {
        if (!active) return;
        setDetail(data);
        setPlaying(false);
        setSelectedTick(data.events[0]?.tick ?? data.ticks[0]?.tick ?? null);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        // Drop the previous round, so its data is never shown under the newly selected round.
        setDetail(null);
        setPlaying(false);
        setSelectedTick(null);
        setError(err instanceof Error ? err.message : "Failed to load round");
      });
    return () => {
      active = false;
    };
  }, [matchId, selectedRound]);

  const sampledTicks = useMemo(
    () => (detail ? uniqueTicks(detail.ticks) : []),
    [detail],
  );

  const currentTickIndex = useMemo(() => {
    if (sampledTicks.length === 0 || selectedTick === null) return 0;
    let bestIdx = 0;
    for (let i = 0; i < sampledTicks.length; i++) {
      if (sampledTicks[i] <= selectedTick) bestIdx = i;
      else break;
    }
    return bestIdx;
  }, [sampledTicks, selectedTick]);

  // Advance one sampled tick (8 game ticks = 0.125s at 64 tick/s) while playing.
  useEffect(() => {
    if (!playing || sampledTicks.length === 0) return;
    const id = setInterval(() => {
      setSelectedTick((prev) => {
        const idx = prev === null ? 0 : sampledTicks.findIndex((t) => t >= prev);
        const nextIdx = idx < 0 ? 0 : idx + 1;
        if (nextIdx >= sampledTicks.length) {
          setPlaying(false);
          return sampledTicks[sampledTicks.length - 1];
        }
        return sampledTicks[nextIdx];
      });
    }, 125);
    return () => clearInterval(id);
  }, [playing, sampledTicks]);

  const currentRoundMeta = useMemo(
    () => rounds.find((r) => r.round === selectedRound) ?? null,
    [rounds, selectedRound],
  );

  const referenceTick =
    currentRoundMeta?.freeze_end_tick ?? currentRoundMeta?.start_tick ?? sampledTicks[0] ?? 0;

  const roundSides = useMemo(
    () => (detail ? buildRoundSideMap(detail.ticks) : new Map<string, string>()),
    [detail],
  );

  const visibleGrenades = useMemo(
    () => (detail ? filterGrenades(detail.grenades, enabledTypes, roundSides, sideFilter) : []),
    [detail, enabledTypes, roundSides, sideFilter],
  );

  const playersAtEvent = useMemo(() => {
    if (!detail || selectedTick === null) return [];
    return playersAtTick(detail.ticks, selectedTick);
  }, [detail, selectedTick]);

  function toggleType(type: string) {
    setEnabledTypes((prev) => {
      const next = new Set(prev);
      if (next.has(type)) next.delete(type);
      else next.add(type);
      return next;
    });
  }

  return (
    <main className="mx-auto max-w-6xl px-6 py-6 text-zinc-100">
      <div className="flex items-center justify-between">
        <div>
          <Link href="/" className="text-xs text-zinc-400 hover:text-zinc-200">
            ← Back to matches
          </Link>
          <h1 className="mt-1 text-xl font-semibold">de_mirage Radar</h1>
        </div>
      </div>

      {error && (
        <p className="mt-4 rounded border border-red-800 bg-red-950/60 px-3 py-2 text-sm text-red-200">
          {error}
        </p>
      )}

      {/* Round selector */}
      <div className="mt-4 flex flex-wrap gap-1.5">
        {rounds.map((r) => {
          const active = r.round === selectedRound;
          return (
            <button
              key={r.round}
              type="button"
              onClick={() => setSelectedRound(r.round)}
              className={`rounded px-2.5 py-1 text-xs font-medium ${
                active
                  ? "bg-amber-500 text-zinc-950"
                  : "bg-zinc-800 text-zinc-200 hover:bg-zinc-700"
              }`}
            >
              R{r.round} {r.winner ? `(${r.winner})` : ""}
            </button>
          );
        })}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-3">
          <MirageRadar
            grenades={visibleGrenades}
            events={detail?.events ?? []}
            playersAtEvent={playersAtEvent}
            playersMeta={detail?.players ?? []}
            selectedEventTick={selectedTick}
          />

          {/* Lightweight round time scrubber */}
          {sampledTicks.length > 0 && selectedTick !== null && (
            <div className="flex items-center gap-3 rounded-lg border border-zinc-800 bg-zinc-900/60 px-3 py-2">
              <button
                type="button"
                onClick={() => {
                  if (!playing && currentTickIndex >= sampledTicks.length - 1) {
                    setSelectedTick(sampledTicks[0]);
                  }
                  setPlaying((p) => !p);
                }}
                className="w-16 rounded bg-zinc-800 px-2.5 py-1 text-xs font-medium text-zinc-100 hover:bg-zinc-700"
              >
                {playing ? "Pause" : "Play"}
              </button>
              <input
                type="range"
                aria-label="Round timeline"
                min={0}
                max={sampledTicks.length - 1}
                value={currentTickIndex}
                onChange={(e) => {
                  setPlaying(false);
                  setSelectedTick(sampledTicks[Number(e.target.value)]);
                }}
                className="flex-1 accent-amber-500"
              />
              <span className="w-24 text-right font-mono text-xs text-zinc-300">
                {formatRoundTime(selectedTick, referenceTick)}{" "}
                <span className="text-zinc-500">t{selectedTick}</span>
              </span>
            </div>
          )}
        </div>

        <aside className="space-y-6">
          {/* Filters */}
          <section className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4">
            <h2 className="text-sm font-medium text-zinc-200">Filters</h2>
            <div className="mt-3 flex gap-1.5">
              {(["ALL", "T", "CT"] as const).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSideFilter(s)}
                  className={`rounded px-2.5 py-1 text-xs font-medium ${
                    sideFilter === s
                      ? "bg-zinc-200 text-zinc-950"
                      : "bg-zinc-800 text-zinc-300 hover:bg-zinc-700"
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {ALL_GRENADE_TYPES.map((type) => {
                const on = enabledTypes.has(type);
                return (
                  <button
                    key={type}
                    type="button"
                    onClick={() => toggleType(type)}
                    className={`rounded px-2.5 py-1 text-xs font-medium capitalize ${
                      on
                        ? "bg-amber-500/20 text-amber-200 ring-1 ring-amber-500/50"
                        : "bg-zinc-800 text-zinc-400 hover:bg-zinc-700"
                    }`}
                  >
                    {type}
                  </button>
                );
              })}
            </div>
            <p className="mt-2 text-xs text-zinc-400">
              Showing {visibleGrenades.length} of {detail?.grenades.length ?? 0} grenades
            </p>
          </section>

          {/* Events */}
          <section className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4">
            <h2 className="text-sm font-medium text-zinc-200">Round events</h2>
            <p className="mt-0.5 text-xs text-zinc-400">
              Click an event to inspect player positions at that tick.
            </p>
            <ul className="mt-3 max-h-[420px] space-y-1.5 overflow-y-auto">
              {(detail?.events ?? []).map((ev, idx) => {
                const active = selectedTick === ev.tick;
                return (
                  <li key={`${ev.tick}-${idx}`}>
                    <button
                      type="button"
                      onClick={() => {
                        setPlaying(false);
                        setSelectedTick(ev.tick);
                      }}
                      className={`w-full rounded px-2.5 py-1.5 text-left text-xs ${
                        active
                          ? "bg-zinc-700 text-zinc-50"
                          : "bg-zinc-800/60 text-zinc-300 hover:bg-zinc-800"
                      }`}
                    >
                      <span className="mr-2 font-mono text-zinc-400">t{ev.tick}</span>
                      {ev.event_type === "kill" ? (
                        <span>
                          {ev.actor_name ?? "?"} → {ev.victim_name ?? "?"}{" "}
                          <span className="text-zinc-400">({ev.weapon})</span>
                        </span>
                      ) : (
                        <span className="text-orange-300">
                          {ev.event_type.replace("_", " ")} ({ev.actor_name ?? "?"})
                        </span>
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
        </aside>
      </div>
    </main>
  );
}
