// Draws the extension icons (Flatty's mark: red square, a house, yellow offset shadow) as PNGs into
// extension/public/icons. No dependencies: shapes are filled with 8×8 supersampling and written with
// Node's zlib. Run once after changing the design: node extension/scripts/make-icons.mjs
import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { deflateSync } from "node:zlib";

const RED = [0xe5, 0x52, 0x42];
const YELLOW = [0xff, 0xc8, 0x57];
const CREAM = [0xff, 0xf9, 0xf3];

// Coordinates in units of the icon's width (0 to 1).
const shadow = { x0: 0.16, y0: 0.16, x1: 1, y1: 1 };
const square = { x0: 0, y0: 0, x1: 0.84, y1: 0.84 };
const house = [[0.42, 0.15], [0.69, 0.42], [0.6, 0.42], [0.6, 0.69], [0.24, 0.69], [0.24, 0.42], [0.15, 0.42]];
const door = { x0: 0.36, y0: 0.52, x1: 0.48, y1: 0.69 };

const inRect = (r, x, y) => x >= r.x0 && x < r.x1 && y >= r.y0 && y < r.y1;
function inPolygon(points, x, y) {
  let inside = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
    const [xi, yi] = points[i];
    const [xj, yj] = points[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** The colour at one point, or null for transparent. Small icons leave out the door. */
function colourAt(x, y, size) {
  if (inRect(square, x, y)) {
    if (inPolygon(house, x, y) && !(size >= 32 && inRect(door, x, y))) return CREAM;
    return RED;
  }
  return inRect(shadow, x, y) ? YELLOW : null;
}

function render(size) {
  const n = 8;
  const pixels = Buffer.alloc(size * size * 4);
  for (let py = 0; py < size; py++) {
    for (let px = 0; px < size; px++) {
      let r = 0, g = 0, b = 0, a = 0;
      for (let sy = 0; sy < n; sy++) {
        for (let sx = 0; sx < n; sx++) {
          const colour = colourAt((px + (sx + 0.5) / n) / size, (py + (sy + 0.5) / n) / size, size);
          if (colour) { r += colour[0]; g += colour[1]; b += colour[2]; a += 1; }
        }
      }
      const offset = (py * size + px) * 4;
      if (a) pixels.set([Math.round(r / a), Math.round(g / a), Math.round(b / a), Math.round((255 * a) / (n * n))], offset);
    }
  }
  return pixels;
}

const CRC_TABLE = Array.from({ length: 256 }, (_, i) => {
  let c = i;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(buffer) {
  let c = 0xffffffff;
  for (const byte of buffer) c = CRC_TABLE[(c ^ byte) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(type, data) {
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length);
  const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body));
  return Buffer.concat([length, body, crc]);
}
function png(size, pixels) {
  const header = Buffer.alloc(13);
  header.writeUInt32BE(size, 0);
  header.writeUInt32BE(size, 4);
  header.set([8, 6, 0, 0, 0], 8); // 8-bit RGBA
  const rows = Buffer.alloc(size * (size * 4 + 1));
  for (let y = 0; y < size; y++) pixels.copy(rows, y * (size * 4 + 1) + 1, y * size * 4, (y + 1) * size * 4);
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk("IHDR", header),
    chunk("IDAT", deflateSync(rows)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

const outDir = fileURLToPath(new URL("../public/icons/", import.meta.url));
mkdirSync(outDir, { recursive: true });
for (const size of [16, 32, 48, 128]) {
  writeFileSync(`${outDir}icon${size}.png`, png(size, render(size)));
  console.log(`icons/icon${size}.png`);
}
