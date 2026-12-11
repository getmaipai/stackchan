/* Face kit studio logic: pack reader, SVG renderer, rules and shuffle.
 * Used inline by docs/dev/face-kit-studio.html (built by scripts/face-kit-studio.py) and by node for the tests.
 * The rules and the shuffle are a port of scripts/face-kit-art.py (banned, clash, shuffle); the tests compare them. */
(function (root) {
  "use strict";

  var SHELF_NUM = { eyes: 0, brows: 1, mouth: 2, nose: 3, top: 4, glasses: 5, cheeks: 6, hat: 7, facial: 8, ears: 9, neck: 10, phones: 11, head: 12 };
  var LAYER_SHELF = [12, 9, 11, 4, 13, 6, 0, 5, 1, 3, 8, 2, 7, 10, 11];
  var ACC = ["hat", "facial", "ears", "neck", "phones", "glasses"];
  var STATES = ["neutral", "happy", "thinking", "surprised", "sleepy"];

  function partId(shelves, shelf, name) {
    var list = shelves[shelf];
    var i = list.indexOf(name);
    return list.indexOf("none") >= 0 && shelf !== "head" ? i : i + 1;
  }

  /* ---- the pack: read the bytes, never the drawing code ---- */
  function parsePack(bytes) {
    var dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    if (String.fromCharCode(bytes[0], bytes[1], bytes[2], bytes[3]) !== "MPK2") throw new Error("This is not a face kit (it does not start with MPK2).");
    var n = bytes[5], index = {};
    if (dv.getUint32(8, true) !== bytes.length) throw new Error("The face kit length does not match its header.");
    for (var i = 0; i < n; i++) {
      var e = 12 + 8 * i;
      var off = dv.getUint16(e + 2, true), len = dv.getUint16(e + 4, true);
      index[bytes[e] * 256 + bytes[e + 1]] = readPart(dv, bytes, off, len);
    }
    return { parts: index, kit: bytes[6], count: n, size: bytes.length };
  }

  function readPart(dv, bytes, off, len) {
    var p = { nshapes: bytes[off], nposes: bytes[off + 1], anchor: bytes[off + 2], flags: bytes[off + 3], w: dv.getUint16(off + 4, true), h: dv.getUint16(off + 6, true),
              ox: dv.getInt16(off + 8, true), oy: dv.getInt16(off + 10, true), poses: [], shapes: [] };
    var o = off + 12;
    for (var k = 0; k < p.nposes; k++, o += 4) p.poses.push([bytes[o], bytes[o + 1], bytes[o + 2], bytes[o + 3]]);
    for (var s = 0; s < p.nshapes; s++) {
      var np = bytes[o + 5], pts = [];
      for (var j = 0; j < np; j++) pts.push([dv.getInt16(o + 6 + 4 * j, true) / 8, dv.getInt16(o + 8 + 4 * j, true) / 8]);
      p.shapes.push({ kind: bytes[o], color: bytes[o + 1], flags: bytes[o + 2], stroke: bytes[o + 3], opacity: bytes[o + 4], pts: pts });
      o += 6 + 4 * np;
    }
    if (o !== off + len) throw new Error("A part is not the size its counts say.");
    return p;
  }

  var ANCHOR = [[100, 112], [220, 112], [100, 58], [220, 58], [160, 56], [160, 150], [160, 180], [160, 214], [24, 128], [296, 128], [160, 120]];

  function hex565(v) {
    var r = (v >> 11) & 31, g = (v >> 5) & 63, b = v & 31;
    var h = function (x) { return ("0" + x.toString(16)).slice(-2); };
    return "#" + h((r << 3) | (r >> 2)) + h((g << 2) | (g >> 4)) + h((b << 3) | (b >> 2));
  }

  function f(n) { return String(Math.round(n * 10) / 10); }

  function shapeSvg(s, pal, ax, ay) {
    var c = pal[s.color], op = s.opacity < 100 ? ' opacity="' + (s.opacity / 100) + '"' : "";
    var paint = s.stroke === 0 ? ' fill="' + c + '" fill-rule="evenodd"' : ' fill="none" stroke="' + c + '" stroke-width="' + s.stroke + '" stroke-linecap="round" stroke-linejoin="round"';
    var P = s.pts.map(function (p) { return [p[0] + ax, p[1] + ay]; });
    if (s.kind === 1) return '<ellipse cx="' + f(P[0][0]) + '" cy="' + f(P[0][1]) + '" rx="' + f(s.pts[1][0]) + '" ry="' + f(s.pts[1][1]) + '"' + paint + op + "/>";
    if (s.kind === 2) return '<rect x="' + f(P[0][0]) + '" y="' + f(P[0][1]) + '" width="' + f(s.pts[1][0]) + '" height="' + f(s.pts[1][1]) + '" rx="' + f(s.pts[2][0]) + '"' + paint + op + "/>";
    if (s.kind === 3) return '<line x1="' + f(P[0][0]) + '" y1="' + f(P[0][1]) + '" x2="' + f(P[1][0]) + '" y2="' + f(P[1][1]) + '" stroke="' + c + '" stroke-width="' + s.stroke + '" stroke-linecap="round"' + op + "/>";
    if (s.kind === 4) return '<polygon points="' + P.map(function (p) { return f(p[0]) + "," + f(p[1]); }).join(" ") + '"' + paint + ' stroke-linejoin="round"' + op + "/>";
    var d = "M " + f(P[0][0]) + " " + f(P[0][1]);
    for (var i = 1; i + 1 < P.length; i += 2) d += " Q " + f(P[i][0]) + " " + f(P[i][1]) + " " + f(P[i + 1][0]) + " " + f(P[i + 1][1]);
    if (s.stroke === 0 || (s.flags & 16)) d += " Z";
    return '<path d="' + d + '"' + paint + op + "/>";
  }

  /* One face as an SVG string, composed in the firmware's layer order. ids[14] by shelf number, state 0 to 4. */
  function renderFace(pack, ids, pal565, state, groupPct, w, h) {
    var pal = pal565.map(hex565), out = [], scaled = false, layer, sh, part;
    out.push('<rect width="320" height="240" fill="' + pal[1] + '"/>');
    for (var l = 0; l < LAYER_SHELF.length; l++) {
      sh = LAYER_SHELF[l];
      if (!ids[sh]) continue;
      part = pack.parts[sh * 256 + ids[sh]];
      if (!part) throw new Error("This look uses a part this robot does not have. Update the face kit, then try again.");
      var pose = sh === 11 ? (l === 2 ? 0 : 1) : Array.isArray(state) ? (state[sh] || 0) : state;
      if (part.nposes > 0) pose = Math.min(pose, part.nposes - 1);
      var runs = part.nposes > 0 ? [[part.poses[pose][0], part.poses[pose][1]], [part.poses[pose][2], part.poses[pose][3]]] : [[0, part.nshapes]];
      var ax = ANCHOR[part.anchor][0] + part.ox - part.w / 2, ay = ANCHOR[part.anchor][1] + part.oy - part.h / 2;
      var body = "";
      runs.forEach(function (r) { for (var i = r[0]; i < r[0] + r[1]; i++) body += shapeSvg(part.shapes[i], pal, ax, ay); });
      if (l > 0 && groupPct !== 100) body = '<g transform="translate(160 120) scale(' + groupPct / 100 + ') translate(-160 -120)">' + body + "</g>";
      out.push(body);
    }
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 240" width="' + (w || 320) + '" height="' + (h || 240) + '">' + out.join("") + "</svg>";
  }

  /* ---- rules, ported from scripts/face-kit-art.py ---- */
  function kit(data) {
    var S = data.shelves, hues = data.hues;
    function g(r, k) { return r[k] == null ? "none" : r[k]; }

    function clash(r) {
      if ((g(r, "head") === "mug" || g(r, "head") === "teapot") && (g(r, "hat") !== "none" || g(r, "top") !== "none")) return "a cup or pot has its own rim; take the hat or top piece off";
      if (g(r, "hat") !== "none" && g(r, "top") !== "none") return "a hat on top of a top piece";
      if (g(r, "hat") !== "none" && g(r, "phones") === "over") return "a hat with over-ear headphones";
      if (g(r, "glasses") !== "none" && r.eyes === "visor") return "glasses over a visor";
      if (g(r, "glasses") !== "none" && ["slit", "glowing"].indexOf(r.eyes) >= 0) return "These eyes do not fit inside glasses. Take the glasses off or pick other eyes.";
      if (g(r, "glasses") === "shades" && ["glowing", "sparkle", "spiral"].indexOf(r.eyes) >= 0) return "shades hide the eye design";
      if (g(r, "facial") === "moustache" && ["round", "snout"].indexOf(r.nose) >= 0) return "a moustache on a big nose";
      if ((g(r, "facial") === "beard" || g(r, "facial") === "goatee") && g(r, "neck") === "bowtie") return "a beard over a bow tie";
      if ((g(r, "ears") === "pointed" || g(r, "ears") === "round") && g(r, "head") !== "none") return "ear shapes only on the plain head";
      if (g(r, "ears") !== "none" && g(r, "phones") !== "none") return "earrings and headphones on the same ear";
      if (g(r, "hat") === "tophat" && ["lamp", "kite", "moth"].indexOf(g(r, "head")) >= 0) return "a top hat on a head with no flat top";
      if (ACC.filter(function (k) { return g(r, k) !== "none"; }).length > 3) return "more than three accessories";
      return null;
    }

    function banned(r) {
      var hue = hues[r.palette], hd = g(r, "head");
      if (r.glasses === "round" && r.top === "bob" && hue === "blue") return "round glasses with a bob on a blue face";
      if (r.glasses === "round" && r.top === "bob") return "round glasses with a bob (generic is fine; blue is the banned color, kept off here too)";
      if (r.nose === "round" && hue === "pink") return "round nose on a pink face";
      if (r.top === "spikes" && hue === "yellow") return "hair spikes on a yellow face";
      if (r.top === "spikes" && r.eyes === "glowing" && (hue === "orange" || hue === "red")) return "flame-like top with glowing eyes on a warm face";
      if (r.scary && !((r.eyes === "glowing" || r.eyes === "scanner") && hue === "black")) return "scary look only on the black chrome palette with glowing eyes";
      if (!r.scary && (r.eyes === "scanner" || r.brows === "ridge" || r.mouth === "jaw" || r.top === "skull" || r.cheeks === "plates")) return "the robot's skull parts outside Robo";
      if (!r.scary && r.eyes === "glowing" && r.brows === "angry" && r.cheeks === "circuit") return "the scary-robot combination outside the robot character";
      if (data.forbidden.indexOf(hd) >= 0) return "a head shape taken from the reference posters";
      if (hd === "acorn" && r.top !== "none") return "a leaf or tuft on a nut-shaped body";
      if ((hd === "jellyfish" || hd === "moth") && (r.top === "tuft" || r.top === "spikes")) return "a hair piece on a creature head";
      if (hd === "hex" && r.eyes === "glowing" && r.brows === "angry") return "the scary-robot look outside Robo";
      var why = clash(r);
      if (why) return why;
      var chk = [["hat", g(r, "hat")], ["facial", g(r, "facial")], ["ears", g(r, "ears")], ["neck", g(r, "neck")], ["phones", g(r, "phones")], ["head", hd],
                 ["eyes", r.eyes], ["brows", r.brows], ["mouth", r.mouth], ["nose", r.nose], ["top", r.top], ["glasses", r.glasses], ["cheeks", r.cheeks]];
      for (var i = 0; i < chk.length; i++) if (S[chk[i][0]].indexOf(chk[i][1]) < 0) return "unknown part " + chk[i][1] + " on shelf " + chk[i][0];
      return null;
    }

    function lum(hexc) {
      var v = [1, 3, 5].map(function (i) { var x = parseInt(hexc.substr(i, 2), 16) / 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); });
      return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
    }
    function contrast(a, b) { var x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }
    function contrastProblems(name) {
      var p = data.palettes[name], bad = [];
      data.contrast_rules.forEach(function (c) { if (contrast(p[c[0]], p[c[1]]) < c[2]) bad.push(name + ": " + c[0] + " on " + c[1]); });
      return bad;
    }

    var B32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";
    function seedToInt(seed) {
      var n = 0, s = seed.toUpperCase().replace(/O/g, "0").replace(/I/g, "1").replace(/L/g, "1");
      for (var i = 0; i < s.length; i++) {
        var k = B32.indexOf(s[i]);
        if (k < 0) throw new Error("That seed has letters we do not use. Seeds use 0 to 9 and A to Z without I, L, O and U.");
        n = (n * 32 + k) % 1073741824;
      }
      return n;
    }
    function intToSeed(n) {
      n = n % 1073741824;
      var out = "";
      [25, 20, 15, 10, 5, 0].forEach(function (sh) { out += B32[(n >>> sh) & 31]; });
      return out;
    }
    function mulberry32(a) {
      var t = a >>> 0;
      return function () {
        t = (t + 0x6D2B79F5) >>> 0;
        var x = Math.imul(t ^ (t >>> 15), t | 1);
        x ^= x + Math.imul(x ^ (x >>> 7), x | 61);
        return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
      };
    }
    var NONE_W = { hat: 5, facial: 5, ears: 6, neck: 5, phones: 6, glasses: 3, head: 4, top: 2, nose: 2, cheeks: 1, brows: 1 };
    function pick(rng, shelf, parts) {
      var w = parts.map(function (p) { return p === "none" ? (NONE_W[shelf] || 1) : 1; });
      var total = w.reduce(function (a, b) { return a + b; }, 0), t = rng() * total;
      for (var i = 0; i < parts.length; i++) { t -= w[i]; if (t < 0) return parts[i]; }
      return parts[parts.length - 1];
    }
    function shuffle(seed, locks, tries) {
      locks = locks || {};
      tries = tries || 60;
      var base = seedToInt(seed);
      for (var attempt = 0; attempt < tries; attempt++) {
        var rng = mulberry32((base + Math.imul(attempt, 0x9E3779B1)) >>> 0);
        var r = { palette: locks.palette || data.shuffle_palettes[Math.floor(rng() * data.shuffle_palettes.length)] };
        Object.keys(S).forEach(function (sh) { r[sh] = Object.prototype.hasOwnProperty.call(locks, sh) ? locks[sh] : pick(rng, sh, S[sh]); });
        if (r.palette !== "chrome" && banned(r) === null && contrastProblems(r.palette).length === 0) return { recipe: r, attempts: attempt + 1 };
      }
      throw new Error("These locked parts cannot go together. Unlock a part and shuffle again.");
    }
    return { banned: banned, clash: clash, contrastProblems: contrastProblems, shuffle: shuffle, seedToInt: seedToInt, intToSeed: intToSeed, mulberry32: mulberry32 };
  }

  root.FaceKit = { parsePack: parsePack, renderFace: renderFace, kit: kit, partId: partId, hex565: hex565, SHELF_NUM: SHELF_NUM, STATES: STATES };
  if (typeof module !== "undefined") module.exports = root.FaceKit;
})(typeof window !== "undefined" ? window : globalThis);
