/* Imhof-style relief shading, drawn in the browser from open elevation tiles.
   Elevation: Terrarium tiles (Mapzen / AWS Open Data), value = R*256 + G + B/256 - 32768 metres.
   Shading: three light directions (north-west strongest, plus west and north) so no slope
   facing away from the main light goes flat. Colours follow Eduard Imhof's Swiss relief:
   lit slopes warm and pale, shadows cool blue-violet, low ground slightly blue-green
   (aerial perspective), high ground warmer. */
"use strict";
(function () {
  if (typeof L === "undefined") return;
  const SRC = "https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{z}/{x}/{y}.png";
  const LIGHT = [[315, 0.55], [270, 0.25], [0, 0.20]];   // azimuth (degrees), weight
  const ALT = 45 * Math.PI / 180;
  const mix = (a, b, t) => a + (b - a) * t;
  const SHADOW = [92, 104, 140], LIT = [255, 248, 222], LOW = [190, 208, 196], HIGH = [233, 216, 178];

  L.GridLayer.Relief = L.GridLayer.extend({
    options: { maxNativeZoom: 15, maxZoom: 19, tileSize: 256, opacity: 1, overlay: false, glow: false },
    createTile: function (c, done) {
      const tile = document.createElement("canvas");
      tile.width = tile.height = 256;
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.onload = () => {
        try { this._draw(tile, img, c); done(null, tile); } catch (e) { done(e, tile); }
      };
      img.onerror = () => done(new Error("elevation tile"), tile);
      img.src = L.Util.template(SRC, { z: c.z, x: c.x, y: c.y });
      return tile;
    },
    _draw: function (tile, img, c) {
      const W = 256, ctx = tile.getContext("2d");
      ctx.drawImage(img, 0, 0);
      const src = ctx.getImageData(0, 0, W, W), d = src.data;
      const el = new Float32Array(W * W);
      let lo = 1e9, hi = -1e9;
      for (let i = 0; i < W * W; i++) {
        const v = d[i * 4] * 256 + d[i * 4 + 1] + d[i * 4 + 2] / 256 - 32768;
        el[i] = v; if (v < lo) lo = v; if (v > hi) hi = v;
      }
      const lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * (c.y + 0.5) / Math.pow(2, c.z))));
      const res = 156543.03 * Math.cos(lat) / Math.pow(2, c.z);       // metres per pixel
      const exag = Math.max(1.3, Math.min(7, 9 - c.z * 0.55));           // more lift at small scales; New Jersey is flat
      if (this.options.glow) return this._glow(ctx, el, W, c, res, exag);
      const out = ctx.createImageData(W, W), o = out.data;
      const at = (x, y) => el[Math.min(W - 1, Math.max(0, y)) * W + Math.min(W - 1, Math.max(0, x))];
      for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) {
        const dzdx = ((at(x + 1, y - 1) + 2 * at(x + 1, y) + at(x + 1, y + 1)) - (at(x - 1, y - 1) + 2 * at(x - 1, y) + at(x - 1, y + 1))) / (8 * res) * exag;
        const dzdy = ((at(x - 1, y + 1) + 2 * at(x, y + 1) + at(x + 1, y + 1)) - (at(x - 1, y - 1) + 2 * at(x, y - 1) + at(x + 1, y - 1))) / (8 * res) * exag;
        const slope = Math.atan(Math.hypot(dzdx, dzdy)), aspect = Math.atan2(dzdy, -dzdx);
        let s = 0;
        for (const [az, w] of LIGHT) {
          const azr = (360 - az + 90) * Math.PI / 180;
          s += w * Math.max(0, Math.cos(ALT) * Math.cos(slope) + Math.sin(ALT) * Math.sin(slope) * Math.cos(azr - aspect));
        }
        s = Math.min(1, s / Math.cos(0.02));
        const e = el[y * W + x], water = e <= 0.5;
        const h = Math.max(0, Math.min(1, (e - 0) / 900));              // 0 m to 900 m tint ramp
        const i4 = (y * W + x) * 4;
        for (let k = 0; k < 3; k++) {
          const base = mix(LOW[k], HIGH[k], Math.sqrt(h));
          const shaded = s < 0.71 ? mix(SHADOW[k], base, s / 0.71) : mix(base, LIT[k], (s - 0.71) / 0.29);
          o[i4 + k] = water ? [196, 216, 230][k] : shaded;
        }
        o[i4 + 3] = this.options.overlay ? (water ? 0 : Math.round(Math.abs(s - 0.71) * 300)) : 255;
      }
      ctx.putImageData(out, 0, 0);
    },
  });
  /* Night glow: contour lines as bright lamplight on near-black, after backlit wall maps.
     A thin bright line is drawn over two blurred copies of itself, the usual "firefly" glow.
     Contour interval shrinks as you zoom in; every fifth line (index contour) is brighter. */
  L.GridLayer.Relief.prototype._glow = function (ctx, el, W, c, res, exag) {
    const iv = c.z >= 15 ? 5 : c.z >= 13 ? 10 : c.z >= 11 ? 20 : c.z >= 9 ? 40 : 100;
    const line = ctx.createImageData(W, W), o = line.data;
    const band = (v) => Math.floor(v / iv);
    for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x, e = el[i], i4 = i * 4;
      const r = x < W - 1 ? el[i + 1] : e, b = y < W - 1 ? el[i + W] : e;
      const coast = (e > 0.5) !== (r > 0.5) || (e > 0.5) !== (b > 0.5);
      const cross = band(e) !== band(r) || band(e) !== band(b);
      if (coast) { o[i4] = 140; o[i4 + 1] = 200; o[i4 + 2] = 255; o[i4 + 3] = 255; }
      else if (cross && e > 0.5) {
        const idx = Math.max(band(e), band(r), band(b)) % 5 === 0;
        const t = Math.min(1, Math.sqrt(Math.max(0, e) / 1200));        // higher ground: whiter light
        o[i4] = 255; o[i4 + 1] = Math.round(176 + 60 * t); o[i4 + 2] = Math.round(92 + 110 * t);
        o[i4 + 3] = idx ? 255 : 150;
      }
    }
    ctx.fillStyle = "#0b0805"; ctx.fillRect(0, 0, W, W);
    const tmp = document.createElement("canvas"); tmp.width = tmp.height = W;
    tmp.getContext("2d").putImageData(line, 0, 0);
    ctx.globalCompositeOperation = "lighter";
    for (const [blur, a] of [[6, 0.55], [2.5, 0.7], [0, 1]]) { ctx.filter = blur ? `blur(${blur}px)` : "none"; ctx.globalAlpha = a; ctx.drawImage(tmp, 0, 0); }
    ctx.filter = "none"; ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
  };
  L.gridLayer.relief = (opts) => new L.GridLayer.Relief(opts);
})();
