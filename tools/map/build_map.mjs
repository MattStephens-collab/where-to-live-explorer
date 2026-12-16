// Builds site/data/map.json: U.S. state outlines as SVG paths plus an (x, y)
// position for each metro, projected with the same Albers USA projection that
// us-atlas uses (Alaska and Hawaii shown as insets). Puerto Rico falls outside
// that projection, so its metros are left off the map.
//
// Usage: cd tools/map && npm install && node build_map.mjs
import { readFileSync, writeFileSync } from "node:fs";
import { geoAlbersUsa, geoPath } from "d3-geo";
import { feature, mesh } from "topojson-client";

const root = new URL("../../", import.meta.url);
const us = JSON.parse(readFileSync(new URL("node_modules/us-atlas/states-albers-10m.json", import.meta.url)));
const path = geoPath(); // the file is already projected to a 975 x 610 canvas
const round = d => d.replace(/\d+\.\d+/g, n => (+n).toFixed(1));

const nation = round(path(feature(us, us.objects.nation)));
const borders = round(path(mesh(us, us.objects.states, (a, b) => a !== b)));

const projection = geoAlbersUsa().scale(1300).translate([487.5, 305]);
const points = {};
const csv = readFileSync(new URL("data/geo/cbsa_points_2025.csv", root), "utf8").trim().split("\n").slice(1);
for (const line of csv) {
  const [code, lat, lon] = line.split(",");
  const p = projection([+lon, +lat]);
  if (p) points[code] = [+p[0].toFixed(1), +p[1].toFixed(1)];
}
writeFileSync(new URL("site/data/map.json", root),
  JSON.stringify({ width: 975, height: 610, nation, borders, points }));
console.log(`map.json: ${Object.keys(points).length} metros placed`);
