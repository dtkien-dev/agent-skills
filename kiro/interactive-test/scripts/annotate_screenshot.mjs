#!/usr/bin/env node
// Draw red boxes on a PNG screenshot and write the result to a new file.
//
// Usage: node annotate_screenshot.mjs <input.png> <output.png> <box> [<box> ...]
//            [--scale N] [--thickness N]
//
// A box is `x,y,width,height` or Android bounds `[x1,y1][x2,y2]`. Coordinates are
// multiplied by --scale first (for example 3 for iOS points on a 3x screenshot, or
// the page's devicePixelRatio for CSS pixels). The input file is never changed.
// Uses only Node built-ins; supports 8-bit RGB and RGBA non-interlaced PNG, which
// is what Playwright, Maestro, adb, and simctl write.

import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { inflateSync, deflateSync } from 'node:zlib';

const SIGNATURE = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
const RED = [255, 0, 0, 255];

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

function crc32(buf) {
  let c = 0xffffffff;
  for (const b of buf) c = CRC_TABLE[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

function chunk(type, data) {
  const head = Buffer.alloc(8);
  head.writeUInt32BE(data.length, 0);
  head.write(type, 4, 'ascii');
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([head.subarray(4), data])), 0);
  return Buffer.concat([head, data, crc]);
}

function decode(file) {
  if (!file.subarray(0, 8).equals(SIGNATURE)) throw new Error('input is not a PNG file');
  let pos = 8;
  let ihdr;
  const idat = [];
  while (pos < file.length) {
    const len = file.readUInt32BE(pos);
    const type = file.toString('ascii', pos + 4, pos + 8);
    const data = file.subarray(pos + 8, pos + 8 + len);
    if (type === 'IHDR') ihdr = data;
    else if (type === 'IDAT') idat.push(data);
    else if (type === 'IEND') break;
    pos += 12 + len;
  }
  if (!ihdr) throw new Error('PNG has no IHDR chunk');
  const width = ihdr.readUInt32BE(0);
  const height = ihdr.readUInt32BE(4);
  const [depth, colorType, , , interlace] = ihdr.subarray(8, 13);
  if (depth !== 8 || (colorType !== 2 && colorType !== 6) || interlace !== 0) {
    throw new Error(`unsupported PNG (bit depth ${depth}, color type ${colorType}, interlace ${interlace}); need 8-bit RGB or RGBA, non-interlaced`);
  }
  const bpp = colorType === 6 ? 4 : 3;
  const stride = width * bpp;
  const raw = inflateSync(Buffer.concat(idat));
  const pixels = Buffer.alloc(stride * height);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (stride + 1)];
    const src = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1));
    const row = pixels.subarray(y * stride, (y + 1) * stride);
    const prev = y > 0 ? pixels.subarray((y - 1) * stride, y * stride) : null;
    for (let i = 0; i < stride; i++) {
      const a = i >= bpp ? row[i - bpp] : 0;
      const b = prev ? prev[i] : 0;
      const c = prev && i >= bpp ? prev[i - bpp] : 0;
      let v;
      switch (filter) {
        case 0: v = 0; break;
        case 1: v = a; break;
        case 2: v = b; break;
        case 3: v = (a + b) >> 1; break;
        case 4: {
          const p = a + b - c;
          const pa = Math.abs(p - a);
          const pb = Math.abs(p - b);
          const pc = Math.abs(p - c);
          v = pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
          break;
        }
        default: throw new Error(`invalid PNG filter type ${filter} on row ${y}`);
      }
      row[i] = (src[i] + v) & 0xff;
    }
  }
  return { width, height, bpp, colorType, pixels };
}

function encode({ width, height, bpp, colorType, pixels }) {
  const stride = width * bpp;
  const raw = Buffer.alloc((stride + 1) * height);
  for (let y = 0; y < height; y++) pixels.copy(raw, y * (stride + 1) + 1, y * stride, (y + 1) * stride);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8;
  ihdr[9] = colorType;
  return Buffer.concat([
    SIGNATURE,
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(raw)),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

function parseBox(text) {
  const bounds = text.match(/^\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]$/);
  if (bounds) {
    const [x1, y1, x2, y2] = bounds.slice(1).map(Number);
    return { x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
  }
  const parts = text.split(',').map(Number);
  if (parts.length !== 4 || parts.some(Number.isNaN)) {
    throw new Error(`invalid box "${text}"; use x,y,width,height or [x1,y1][x2,y2]`);
  }
  const [x, y, w, h] = parts;
  return { x, y, w, h };
}

function drawBox(img, box, scale, thickness) {
  const { width, height, bpp, pixels } = img;
  const x1 = Math.round(box.x * scale);
  const y1 = Math.round(box.y * scale);
  const x2 = Math.round((box.x + box.w) * scale) - 1;
  const y2 = Math.round((box.y + box.h) * scale) - 1;
  if (x2 < 0 || y2 < 0 || x1 >= width || y1 >= height || x2 < x1 || y2 < y1) {
    throw new Error(`box ${JSON.stringify(box)} at scale ${scale} is outside the ${width}x${height} image`);
  }
  const set = (x, y) => {
    if (x < 0 || y < 0 || x >= width || y >= height) return;
    const o = (y * width + x) * bpp;
    for (let k = 0; k < bpp; k++) pixels[o + k] = RED[k];
  };
  // The border is drawn outside the box so it does not cover the boxed content.
  for (let t = 1; t <= thickness; t++) {
    for (let x = x1 - t; x <= x2 + t; x++) { set(x, y1 - t); set(x, y2 + t); }
    for (let y = y1 - t; y <= y2 + t; y++) { set(x1 - t, y); set(x2 + t, y); }
  }
}

function main(argv) {
  const positional = [];
  let scale = 1;
  let thickness;
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--scale') scale = Number(argv[++i]);
    else if (argv[i] === '--thickness') thickness = Number(argv[++i]);
    else positional.push(argv[i]);
  }
  if (positional.length < 3 || !(scale > 0) || (thickness !== undefined && !(thickness >= 1))) {
    console.error('Usage: node annotate_screenshot.mjs <input.png> <output.png> <box> [<box> ...] [--scale N] [--thickness N]');
    process.exit(2);
  }
  const [input, output, ...boxes] = positional;
  if (resolve(input) === resolve(output)) throw new Error('output must differ from input; keep the raw screenshot');
  const img = decode(readFileSync(input));
  const t = thickness ?? Math.max(3, Math.round(img.width / 400));
  for (const b of boxes) drawBox(img, parseBox(b), scale, t);
  writeFileSync(output, encode(img));
  console.log(`annotated ${boxes.length} box(es): ${output}`);
}

try {
  main(process.argv.slice(2));
} catch (err) {
  console.error(`annotate_screenshot: ${err.message}`);
  process.exit(1);
}
