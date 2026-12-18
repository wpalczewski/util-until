"use client";

import { useEffect, useRef, useState } from "react";
import type { EventOut, GrenadeOut, PlayerOut, TickPlayerOut } from "@/lib/api";
import mirageMapData from "@/lib/mirage-map-data.json";
import { DE_MIRAGE, gameToRadar } from "@/lib/radar";

const CANVAS_SIZE = 768;

const GRENADE_COLORS: Record<string, string> = {
  smoke: "#e4e4e7",
  flash: "#facc15",
  he: "#fb923c",
  molotov: "#ef4444",
  incendiary: "#f87171",
};

const CALLOUT_LABELS: Record<string, string> = {
  BombsiteA: "A SITE",
  BombsiteB: "B SITE",
  CTSpawn: "CT",
  TSpawn: "T",
  SnipersNest: "Window",
  Middle: "Mid",
  TopofMid: "Top Mid",
  PalaceInterior: "Palace",
  Apartments: "Apps",
  TRamp: "Ramp",
  Connector: "Conn",
};

interface MirageRadarProps {
  grenades: GrenadeOut[];
  events: EventOut[];
  playersAtEvent: TickPlayerOut[];
  playersMeta: PlayerOut[];
  selectedEventTick: number | null;
}

export function MirageRadar({
  grenades,
  events,
  playersAtEvent,
  playersMeta,
  selectedEventTick,
}: MirageRadarProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [showCallouts, setShowCallouts] = useState(true);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, CANVAS_SIZE, CANVAS_SIZE);

    // 1. Dark analytical background + subtle tactical grid.
    ctx.fillStyle = "#0b0d12";
    ctx.fillRect(0, 0, CANVAS_SIZE, CANVAS_SIZE);
    ctx.strokeStyle = "#141821";
    ctx.lineWidth = 1;
    const gridStep = CANVAS_SIZE / 16;
    for (let i = gridStep; i < CANVAS_SIZE; i += gridStep) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, CANVAS_SIZE);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i);
      ctx.lineTo(CANVAS_SIZE, i);
      ctx.stroke();
    }

    // 2. Walkable map footprint + bombsite zones (derived from real demo ticks).
    const cellSize = CANVAS_SIZE / mirageMapData.grid;
    ctx.fillStyle = "#1c2230";
    for (const [gx, gy] of mirageMapData.cells) {
      ctx.fillRect(gx * cellSize, gy * cellSize, cellSize + 0.5, cellSize + 0.5);
    }

    ctx.fillStyle = "rgba(245, 158, 11, 0.16)";
    for (const siteCells of Object.values(mirageMapData.sites)) {
      for (const [gx, gy] of siteCells) {
        ctx.fillRect(gx * cellSize, gy * cellSize, cellSize + 0.5, cellSize + 0.5);
      }
    }

    if (showCallouts) {
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      for (const c of mirageMapData.callouts) {
        const label = CALLOUT_LABELS[c.name] ?? c.name;
        const isSite = c.name === "BombsiteA" || c.name === "BombsiteB";
        const pt = gameToRadar(c.x, c.y, DE_MIRAGE, CANVAS_SIZE);
        ctx.font = isSite ? "bold 12px sans-serif" : "10px sans-serif";
        ctx.fillStyle = isSite ? "rgba(251, 191, 36, 0.8)" : "rgba(148, 163, 184, 0.55)";
        ctx.fillText(label, pt.x, pt.y);
      }
      ctx.textAlign = "left";
      ctx.textBaseline = "alphabetic";
    }

    // 3. Grenades: line from throw position to detonation position.
    for (const g of grenades) {
      if (
        g.throw_x == null ||
        g.throw_y == null ||
        g.detonate_x == null ||
        g.detonate_y == null
      ) {
        continue;
      }
      const start = gameToRadar(g.throw_x, g.throw_y, DE_MIRAGE, CANVAS_SIZE);
      const end = gameToRadar(g.detonate_x, g.detonate_y, DE_MIRAGE, CANVAS_SIZE);
      const color = GRENADE_COLORS[g.grenade_type] ?? "#a1a1aa";

      ctx.strokeStyle = color;
      ctx.globalAlpha = 0.75;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(start.x, start.y);
      ctx.lineTo(end.x, end.y);
      ctx.stroke();

      ctx.globalAlpha = 0.95;
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(start.x, start.y, 2.5, 0, Math.PI * 2);
      ctx.fill();

      ctx.beginPath();
      ctx.arc(end.x, end.y, 5, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
    }

    // 4. Events: kills and bomb events.
    for (const ev of events) {
      const isSelected = selectedEventTick !== null && ev.tick === selectedEventTick;
      if (ev.event_type === "kill" && ev.victim_x != null && ev.victim_y != null) {
        const pt = gameToRadar(ev.victim_x, ev.victim_y, DE_MIRAGE, CANVAS_SIZE);
        ctx.strokeStyle = isSelected ? "#ffffff" : "#f43f5e";
        ctx.lineWidth = isSelected ? 2.5 : 1.8;
        const r = isSelected ? 6 : 4.5;
        ctx.beginPath();
        ctx.moveTo(pt.x - r, pt.y - r);
        ctx.lineTo(pt.x + r, pt.y + r);
        ctx.moveTo(pt.x + r, pt.y - r);
        ctx.lineTo(pt.x - r, pt.y + r);
        ctx.stroke();
      } else if (ev.actor_x != null && ev.actor_y != null) {
        const pt = gameToRadar(ev.actor_x, ev.actor_y, DE_MIRAGE, CANVAS_SIZE);
        ctx.fillStyle = ev.event_type === "bomb_defused" ? "#38bdf8" : "#f97316";
        ctx.strokeStyle = isSelected ? "#ffffff" : "#09090b";
        ctx.lineWidth = isSelected ? 2 : 1;
        ctx.beginPath();
        ctx.moveTo(pt.x, pt.y - 7);
        ctx.lineTo(pt.x + 7, pt.y);
        ctx.lineTo(pt.x, pt.y + 7);
        ctx.lineTo(pt.x - 7, pt.y);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }
    }

    // 5. Players at the selected event tick.
    const names = new Map(playersMeta.map((p) => [p.steamid, p.name]));
    for (const p of playersAtEvent) {
      if (!p.is_alive || p.x == null || p.y == null) continue;
      const pt = gameToRadar(p.x, p.y, DE_MIRAGE, CANVAS_SIZE);
      const color = p.side === "CT" ? "#3b82f6" : "#f59e0b";

      // View direction indicator (CS2 yaw: 0 deg = +X, 90 deg = +Y -> canvas -Y).
      if (p.yaw != null) {
        const rad = (-p.yaw * Math.PI) / 180;
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(pt.x, pt.y);
        ctx.lineTo(pt.x + Math.cos(rad) * 11, pt.y + Math.sin(rad) * 11);
        ctx.stroke();
      }

      ctx.fillStyle = color;
      ctx.strokeStyle = "#09090b";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 6, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      const label = names.get(p.steamid);
      if (label) {
        ctx.font = "11px sans-serif";
        ctx.fillStyle = "#e4e4e7";
        ctx.fillText(label, pt.x + 8, pt.y + 3);
      }
    }
  }, [showCallouts, grenades, events, playersAtEvent, playersMeta, selectedEventTick]);

  return (
    <div className="relative overflow-hidden rounded-lg border border-zinc-800 bg-zinc-950">
      <canvas
        ref={canvasRef}
        width={CANVAS_SIZE}
        height={CANVAS_SIZE}
        className="block h-auto w-full"
      />
      <div className="flex items-center justify-between border-t border-zinc-800 bg-zinc-900/80 px-3 py-1.5 text-xs text-zinc-400">
        <span>Analytical view · de_mirage</span>
        <label className="flex cursor-pointer items-center gap-1.5 text-zinc-300">
          <input
            type="checkbox"
            checked={showCallouts}
            onChange={(e) => setShowCallouts(e.target.checked)}
            className="accent-amber-500"
          />
          Callout labels
        </label>
      </div>
    </div>
  );
}
