import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  DE_MIRAGE,
  filterGrenades,
  formatRoundTime,
  gameToRadar,
  playersAtTick,
  uniqueTicks,
} from "./radar.ts";
import type { GrenadeOut, TickPlayerOut } from "./api.ts";

describe("gameToRadar", () => {
  it("maps map origin (pos_x, pos_y) to (0, 0)", () => {
    const pt = gameToRadar(DE_MIRAGE.pos_x, DE_MIRAGE.pos_y);
    assert.deepEqual(pt, { x: 0, y: 0 });
  });

  it("scales coordinates to custom canvasSize", () => {
    // 512x512 canvas is half of 1024x1024 radarSize
    const pt = gameToRadar(-3230 + 500, 1713 - 1000, DE_MIRAGE, 512);
    // (500 / 5) * 0.5 = 50, (1000 / 5) * 0.5 = 100
    assert.deepEqual(pt, { x: 50, y: 100 });
  });
});

describe("playersAtTick", () => {
  const ticks: TickPlayerOut[] = [
    { tick: 104, steamid: "a", x: 1, y: 2, z: 0, yaw: 0, side: "T", is_alive: true, health: 100 },
    { tick: 104, steamid: "b", x: 3, y: 4, z: 0, yaw: 0, side: "CT", is_alive: true, health: 100 },
    { tick: 112, steamid: "a", x: 5, y: 6, z: 0, yaw: 0, side: "T", is_alive: true, health: 100 },
  ];

  it("picks the latest sampled tick <= targetTick", () => {
    const res = playersAtTick(ticks, 110);
    assert.equal(res.length, 2);
    assert.equal(res[0].tick, 104);
  });

  it("falls back to nearest tick if targetTick is earlier than all ticks", () => {
    const res = playersAtTick(ticks, 90);
    assert.equal(res[0].tick, 104);
  });
});

describe("filterGrenades", () => {
  const grenades: GrenadeOut[] = [
    {
      grenade_id: 1,
      round: 1,
      grenade_type: "smoke",
      thrower_steamid: "t1",
      thrower_name: "apEX",
      throw_tick: 100,
      throw_x: 0,
      throw_y: 0,
      throw_z: 0,
      detonate_tick: 200,
      detonate_x: 10,
      detonate_y: 10,
      detonate_z: 0,
    },
    {
      grenade_id: 2,
      round: 1,
      grenade_type: "flash",
      thrower_steamid: "ct1",
      thrower_name: "siuhy",
      throw_tick: 120,
      throw_x: 0,
      throw_y: 0,
      throw_z: 0,
      detonate_tick: 150,
      detonate_x: 20,
      detonate_y: 20,
      detonate_z: 0,
    },
  ];
  const sides = new Map([
    ["t1", "T"],
    ["ct1", "CT"],
  ]);

  it("filters by grenade type and side", () => {
    const res = filterGrenades(grenades, new Set(["smoke"]), sides, "T");
    assert.deepEqual(
      res.map((g) => g.grenade_id),
      [1],
    );
  });
});

describe("uniqueTicks and formatRoundTime", () => {
  it("extracts sorted unique ticks", () => {
    const ticks: TickPlayerOut[] = [
      { tick: 120, steamid: "a", x: 0, y: 0, z: 0, yaw: 0, side: "T", is_alive: true, health: 100 },
      { tick: 104, steamid: "a", x: 0, y: 0, z: 0, yaw: 0, side: "T", is_alive: true, health: 100 },
      { tick: 104, steamid: "b", x: 0, y: 0, z: 0, yaw: 0, side: "CT", is_alive: true, health: 100 },
    ];
    assert.deepEqual(uniqueTicks(ticks), [104, 120]);
  });

  it("formats elapsed round time from referenceTick at 64 tick/s", () => {
    assert.equal(formatRoundTime(1000 + 64 * 65, 1000), "1:05");
    assert.equal(formatRoundTime(1000 - 64 * 3, 1000), "-0:03");
  });
});
