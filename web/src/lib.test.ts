import { describe, expect, it } from "vitest";
import type { Photo } from "./api";
import { applyFilter, exposure, plural, sections } from "./lib";

const p = (id: number, burst: number, burst_size: number, extra: Partial<Photo> = {}) =>
  ({ id, burst, burst_size, decision: null, suggestion: "keep", ...extra }) as Photo;

describe("sections", () => {
  it("keeps bursts together and groups single shots", () => {
    const s = sections([p(1, 1, 1), p(2, 2, 3), p(3, 2, 3), p(4, 2, 3), p(5, 5, 1), p(6, 6, 1)]);
    expect(s.map((x) => [x.burst, x.photos.map((y) => y.id)])).toEqual([
      [false, [1]],
      [true, [2, 3, 4]],
      [false, [5, 6]],
    ]);
  });
});

describe("filters and text", () => {
  it("filters by decision and suggestion", () => {
    const photos = [p(1, 1, 1, { decision: "pick" }), p(2, 2, 1, { suggestion: "reject" }), p(3, 3, 1)];
    expect(applyFilter(photos, "picks").map((x) => x.id)).toEqual([1]);
    expect(applyFilter(photos, "undecided").map((x) => x.id)).toEqual([2, 3]);
    expect(applyFilter(photos, "suggested").map((x) => x.id)).toEqual([1, 3]);
  });
  it("formats exposure and plurals", () => {
    expect(exposure({ focal_length: 85, shutter: "1/250", aperture: 2, iso: 400 })).toBe("85 mm  ·  1/250  ·  f/2  ·  ISO 400");
    expect(plural(1, "photo")).toBe("1 photo");
    expect(plural(3, "photo")).toBe("3 photos");
  });
});
