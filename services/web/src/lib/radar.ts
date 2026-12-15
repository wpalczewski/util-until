import type { GrenadeOut, TickPlayerOut } from "./api";

export interface MapMetadata {
  name: string;
  pos_x: number;
  pos_y: number;
  scale: number;
  radarSize: number;
}

// Standard CS2 de_mirage overview metadata (1024x1024 radar image).
export const DE_MIRAGE: MapMetadata = {
  name: "de_mirage",
  pos_x: -3230,
  pos_y: 1713,
  scale: 5.0,
  radarSize: 1024,
};

export interface RadarPoint {
  x: number;
  y: number;
}

/**
 * Convert CS2 world coordinates (game units) to 2D canvas pixels.
 * Note: game Y points north, while canvas Y points south, so Y is inverted.
 */
export function gameToRadar(
  gameX: number,
  gameY: number,
  map: MapMetadata = DE_MIRAGE,
  canvasSize: number = map.radarSize,
): RadarPoint {
  const ratio = canvasSize / map.radarSize;
  return {
    x: ((gameX - map.pos_x) / map.scale) * ratio,
    y: ((map.pos_y - gameY) / map.scale) * ratio,
  };
}

/**
 * Return player snapshots from the sampled tick closest to `targetTick`
 * (preferring the latest sampled tick <= targetTick).
 */
export function playersAtTick(ticks: TickPlayerOut[], targetTick: number): TickPlayerOut[] {
  if (ticks.length === 0) return [];

  let bestTick: number | null = null;
  for (const row of ticks) {
    if (row.tick <= targetTick && (bestTick === null || row.tick > bestTick)) {
      bestTick = row.tick;
    }
  }

  if (bestTick === null) {
    let minDiff = Infinity;
    for (const row of ticks) {
      const diff = Math.abs(row.tick - targetTick);
      if (diff < minDiff) {
        minDiff = diff;
        bestTick = row.tick;
      }
    }
  }

  return ticks.filter((row) => row.tick === bestTick);
}

/**
 * Build a map from steamid -> side ("T" | "CT") for a round from its ticks.
 */
export function buildRoundSideMap(ticks: TickPlayerOut[]): Map<string, string> {
  const map = new Map<string, string>();
  for (const row of ticks) {
    if (row.side && !map.has(row.steamid)) {
      map.set(row.steamid, row.side);
    }
  }
  return map;
}

export type SideFilter = "ALL" | "T" | "CT";

export function filterGrenades(
  grenades: GrenadeOut[],
  enabledTypes: ReadonlySet<string>,
  roundSides: ReadonlyMap<string, string>,
  sideFilter: SideFilter,
): GrenadeOut[] {
  return grenades.filter((g) => {
    if (!enabledTypes.has(g.grenade_type)) return false;
    if (sideFilter !== "ALL") {
      const side = roundSides.get(g.thrower_steamid);
      if (side !== sideFilter) return false;
    }
    return true;
  });
}

/**
 * Return sorted unique sampled ticks for a round.
 */
export function uniqueTicks(ticks: TickPlayerOut[]): number[] {
  const seen = new Set<number>();
  for (const row of ticks) {
    seen.add(row.tick);
  }
  return Array.from(seen).sort((a, b) => a - b);
}

/**
 * Format a tick offset relative to `referenceTick` (e.g. freeze_end_tick) as m:ss.
 */
export function formatRoundTime(tick: number, referenceTick: number, tickRate = 64): string {
  const totalSec = Math.round((tick - referenceTick) / tickRate);
  const sign = totalSec < 0 ? "-" : "";
  const abs = Math.abs(totalSec);
  const mins = Math.floor(abs / 60);
  const secs = abs % 60;
  return `${sign}${mins}:${secs.toString().padStart(2, "0")}`;
}
