#!/usr/bin/env python3
"""Periksa pantangan desain dan tata letak, lalu ekspor HTML ke PNG/JPG/JPEG/PDF."""
import argparse, base64, colorsys, json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

MM = 96 / 25.4
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"


def font_css():
    """Sematkan font bawaan agar hasil sama di komputer mana pun."""
    css = []
    for f in sorted(FONTS.glob("*.woff2")):
        family = "Poppins" if f.name.startswith("poppins") else "Source Serif 4"
        data = base64.b64encode(f.read_bytes()).decode()
        css.append(f"@font-face{{font-family:'{family}';font-weight:{f.stem.split('-')[-2]};"
                   f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")
    return "".join(css)


def brand_css(path):
    """brand.json: {"utama": "#16294d", "aksen": "#0f7f80", "aksen2": "#a55509", "latar": "#eaf0f7", "teks": "#14213d"}"""
    if not path:
        return ""
    data = json.loads(path.read_text(encoding="utf-8"))
    keys = ("utama", "aksen", "aksen2", "latar", "teks")
    bad = [k for k in keys if k in data and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(data[k]))]
    if bad:
        sys.exit(f"Warna di {path} harus berformat #rrggbb: {bad}")
    return ":root{" + "".join(f"--{k}:{data[k]};" for k in keys if k in data) + "}"


def numbers(text):
    out = {}
    for raw in re.findall(r"\d+(?:[.,]\d+)*", text):
        n = re.sub(r"[.,](?=\d{3}(?!\d))", "", raw).replace(",", ".")
        if n.count(".") <= 1:
            n = format(float(n), "f").rstrip("0").rstrip(".")
        out.setdefault(n, raw)
    return out


# Sisa isian template, kontras, teks bertumpuk, dan teks untuk cek angka
JS_CHECK = r"""() => {
  const out = {placeholder:[], contrast:[], overlap:[], unchecked:[], text:''};
  const name = e => e.tagName.toLowerCase() + (e.getAttribute('class') ? '.' + e.getAttribute('class').trim().split(/\s+/).join('.') : '');
  const rgba = c => { const n = (c.match(/[\d.]+/g) || []).map(Number); return [n[0]||0, n[1]||0, n[2]||0, n.length > 3 ? n[3] : 1]; };
  const mix = (top, under) => [0,1,2].map(i => top[i]*top[3] + under[i]*(1-top[3])).concat(1);
  const lum = c => { const [r,g,b] = c.slice(0,3).map(v => { v /= 255; return v <= .03928 ? v/12.92 : Math.pow((v+.055)/1.055, 2.4); }); return .2126*r + .7152*g + .0722*b; };
  const background = e => {
    const layers = [];
    for (let x = e; x; x = x.parentElement) {
      const s = getComputedStyle(x);
      if (s.backgroundImage !== 'none') return null;
      const c = rgba(s.backgroundColor);
      if (c[3] > 0) layers.push(c);
      if (c[3] === 1) break;
    }
    return layers.reverse().reduce((under, c) => mix(c, under), [255,255,255,1]);
  };
  for (const canvas of document.querySelectorAll('.canvas')) {
    const box = canvas.getBoundingClientRect(), u = Math.min(box.width, box.height), lines = [];
    canvas.querySelectorAll('.ph').forEach(e => out.placeholder.push('kotak foto kosong: ' + e.textContent.trim()));
    canvas.querySelectorAll('[data-contoh]').forEach(e => out.placeholder.push('nilai contoh belum diganti: ' + name(e)));
    const walker = document.createTreeWalker(canvas, NodeFilter.SHOW_TEXT);
    for (let node; (node = walker.nextNode());) {
      const e = node.parentElement, t = node.textContent.trim();
      if (!t || e.closest('style,script')) continue;
      const s = getComputedStyle(e);
      if (s.visibility === 'hidden') continue;
      const range = document.createRange(); range.selectNodeContents(node);
      const rects = [...range.getClientRects()].filter(r => r.width > 1 && r.height > 1);
      if (!rects.length) continue;
      rects.forEach(r => lines.push({r, node, t}));
      (t.match(/\[[^\]]*\p{L}[^\]]*\]/gu) || []).forEach(m => out.placeholder.push(m));
      if (!e.closest('[data-urut]')) out.text += ' ' + t;
      if (e instanceof SVGElement) { out.unchecked.push(t.slice(0,30)); continue; }
      const bg = background(e);
      if (!bg) { out.unchecked.push(t.slice(0,30)); continue; }
      const fg = mix(rgba(s.color), bg), a = lum(fg), b = lum(bg);
      const ratio = (Math.max(a,b)+.05) / (Math.min(a,b)+.05);
      const need = parseFloat(s.fontSize) >= u * .025 ? 3 : 4.5;
      if (ratio < need) out.contrast.push(`${name(e)} "${t.slice(0,25)}" ${ratio.toFixed(2)}:1 (minimal ${need}:1)`);
    }
    for (let i = 0; i < lines.length; i++) for (let j = i+1; j < lines.length; j++) {
      const a = lines[i], b = lines[j];
      if (a.node === b.node) continue;
      const w = Math.min(a.r.right,b.r.right) - Math.max(a.r.left,b.r.left);
      const h = Math.min(a.r.bottom,b.r.bottom) - Math.max(a.r.top,b.r.top);
      if (w > 2 && h > .35 * Math.min(a.r.height,b.r.height)) out.overlap.push(`"${a.t.slice(0,25)}" dengan "${b.t.slice(0,25)}"`);
    }
  }
  return out;
}"""
PRESETS = {  # lebar x tinggi (px CSS), sisi pendek dulu untuk kertas
    "a5": (148 * MM, 210 * MM), "a4": (210 * MM, 297 * MM), "a3": (297 * MM, 420 * MM),
    "letter": (816, 1056), "ig-post": (1080, 1080), "ig-portrait": (1080, 1350),
    "story": (1080, 1920), "slide-hd": (1920, 1080), "banner": (1500, 500),
}


def size_px(spec, orientation):
    if spec.lower() in PRESETS:
        w, h = PRESETS[spec.lower()]
    else:
        m = re.fullmatch(r"([\d.]+)x([\d.]+)(px|mm|cm|in)?", spec.lower().replace(" ", "").replace(",", "."))
        if not m:
            sys.exit(f"Ukuran tidak dikenal: {spec}")
        k = {"px": 1, "mm": MM, "cm": 10 * MM, "in": 96, None: 1}[m[3]]
        w, h = float(m[1]) * k, float(m[2]) * k
    if orientation and ((orientation == "portrait" and w > h) or (orientation == "landscape" and h > w)):
        w, h = h, w
    return round(w), round(h)


JS = r"""(web) => {
  const colorProps = ['color','backgroundColor','borderTopColor','borderLeftColor','borderRightColor','borderBottomColor','fill','stroke'];
  const out = {gradient:[], emoji:[], glow:[], colors:[], side:[], layout:[], small:[]};
  const name = e => e.tagName.toLowerCase() + (e.getAttribute('class') ? '.' + e.getAttribute('class').trim().split(/\s+/).join('.') : '');
  const emoji = /[\p{Extended_Pictographic}\u{1F1E6}-\u{1F1FF}]|[:;]-?[)(DP](?=\s|$)/u;
  const plain = /[©®™↔↕↩↪‼⁉]/g;
  const shadowGlow = v => v && v !== 'none' && v.split(/,(?![^(]*\))/).some(s => {
    const n = (s.replace(/rgba?\([^)]*\)/,'').match(/-?[\d.]+px/g) || []).map(parseFloat);
    const c = (s.match(/rgba?\(([^)]*)\)/) || [,'0,0,0'])[1].split(',').map(Number);
    return n.length >= 3 && Math.abs(n[0]) < 2 && Math.abs(n[1]) < 2 && n[2] > 0 && Math.max(...c.slice(0,3)) - Math.min(...c.slice(0,3)) > 40;
  });
  for (const e of document.querySelectorAll('body, body *')) {
    if (['SCRIPT','STYLE'].includes(e.tagName)) continue;
    for (const pseudo of [null, '::before', '::after']) {
      const s = getComputedStyle(e, pseudo);
      if (pseudo && ['none','normal'].includes(s.content)) continue;
      if (s.display === 'none' || s.visibility === 'hidden') continue;
      if (/gradient\(/.test(s.backgroundImage + s.borderImageSource + s.maskImage) || /gradient/i.test(e.tagName)) out.gradient.push(name(e));
      if (shadowGlow(s.boxShadow) || shadowGlow(s.textShadow) || /drop-shadow\([^)]*\)?\s*0px 0px [1-9]/.test(s.filter)) out.glow.push(name(e));
      const own = pseudo ? s.content : [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ');
      if (emoji.test(own.replace(plain, ''))) out.emoji.push(name(e) + ': ' + own.trim().slice(0, 40));
      for (const p of colorProps) {
        if (p.startsWith('border') && parseFloat(s[p.replace('Color','Width')]) === 0) continue;
        if ((p === 'fill' || p === 'stroke') && !(e instanceof SVGElement)) continue;
        out.colors.push([s[p], name(e)]);
      }
      const l = parseFloat(s.borderLeftWidth), r = parseFloat(s.borderRightWidth), t = parseFloat(s.borderTopWidth);
      if (l >= 3 && l > t + 1) out.side.push([s.borderLeftColor, name(e)]);
      if (r >= 3 && r > t + 1) out.side.push([s.borderRightColor, name(e)]);
      // strip sempit di sisi blok yang dibuat dengan pseudo-element
      if (pseudo && parseFloat(s.width) >= 3 && parseFloat(s.width) <= 16 && parseFloat(s.height) > 30 && s.position === 'absolute')
        out.side.push([s.backgroundColor, name(e)]);
    }
  }
  if (web) {
    if (document.documentElement.scrollWidth > innerWidth + 1) out.layout.push('ada gulir horizontal pada lebar ' + innerWidth + 'px');
    return out;
  }
  const canvases = [...document.querySelectorAll('.canvas')];
  if (!canvases.length) out.layout.push('tidak ada elemen .canvas');
  for (const c of canvases) {
    const box = c.getBoundingClientRect();
    for (const e of c.querySelectorAll('*')) {
      const r = e.getBoundingClientRect(), s = getComputedStyle(e);
      if (!r.width || !r.height || s.visibility === 'hidden') continue;
      const hasText = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
      if (hasText && (r.right > box.right + 1 || r.bottom > box.bottom + 1 || r.left < box.left - 1 || r.top < box.top - 1))
        out.layout.push('teks keluar kanvas: ' + name(e));
      if (!(e instanceof SVGElement) && s.overflow !== 'visible' && (e.scrollHeight > e.clientHeight + 2 || e.scrollWidth > e.clientWidth + 2))
        out.layout.push('isi terpotong: ' + name(e));
      if (hasText && !(e instanceof SVGElement) && parseFloat(s.fontSize) < Math.min(box.width, box.height) * 0.0065)
        out.small.push(name(e) + ' ' + s.fontSize);
    }
  }
  return out;
}"""


def is_neon(css):
    n = [float(x) for x in re.findall(r"[\d.]+", css)]
    if not css.startswith("rgb") or len(n) < 3 or (len(n) > 3 and n[3] == 0):
        return False
    r, g, b = (x / 255 for x in n[:3])
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    deg = h * 360
    return s >= 0.9 and 0.45 <= l <= 0.75 and max(r, g, b) >= 0.95 and (60 <= deg <= 200 or 270 <= deg <= 345)


def violations(found, allow):
    bad = []
    for key, label in (("gradient", "gradient"), ("emoji", "emoji/emoticon"), ("glow", "efek glow")):
        if found[key] and key not in allow:
            bad.append(f"{label}: {sorted(set(found[key]))[:5]}")
    neon = sorted({f"{who} {c}" for c, who in found["colors"] if is_neon(c)})
    if neon and "neon" not in allow:
        bad.append(f"warna neon: {neon[:5]}")
    side_colors = {c for c, _ in found["side"]}
    if len(side_colors) >= 2 and len(found["side"]) >= 2 and "sidetabs" not in allow:
        bad.append(f"tab samping warna-warni: {sorted({w for _, w in found['side']})[:5]}")
    for key, label in (("placeholder", "isian template belum diganti"), ("contrast", "kontras rendah"),
                       ("overlap", "teks bertumpuk")):
        if found.get(key) and key not in allow:
            bad.append(f"{label}: {sorted(set(found[key]))[:8]}")
    if found["layout"]:
        bad.append(f"tata letak: {sorted(set(found['layout']))[:8]}")
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html", type=Path)
    ap.add_argument("--size", default="a4")
    ap.add_argument("--orientation", choices=["portrait", "landscape"])
    ap.add_argument("--formats", default="png")
    ap.add_argument("--scale", type=float, default=2)
    ap.add_argument("--allow", default="", help="gradient,emoji,neon,glow,sidetabs (bila user meminta); placeholder,contrast,overlap (bila salah deteksi)")
    ap.add_argument("--source", type=Path, help="materi.md untuk mencocokkan angka")
    ap.add_argument("--brand", type=Path, help="brand.json berisi warna")
    ap.add_argument("--out", default="infografis")
    ap.add_argument("--web", action="store_true")
    a = ap.parse_args()
    allow = {x.strip() for x in a.allow.split(",") if x.strip()}
    formats = [f.strip().lower() for f in a.formats.split(",")]
    if set(formats) - {"png", "jpg", "jpeg", "pdf"}:
        sys.exit("Format yang didukung: png, jpg, jpeg, pdf")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    url = a.html.resolve().as_uri()
    brand = brand_css(a.brand)
    source = numbers(a.source.read_text(encoding="utf-8")) if a.source else None

    with sync_playwright() as p:
        browser = p.chromium.launch()
        if a.web:
            bad = []
            for label, width in (("hp", 390), ("laptop", 1280)):
                page = browser.new_page(viewport={"width": width, "height": 850})
                page.goto(url, wait_until="networkidle")
                bad += violations(page.evaluate(JS, True), allow)
                page.screenshot(path=f"{out}-{label}.png", full_page=True)
                print(f"tangkapan layar: {out}-{label}.png")
                page.close()
            browser.close()
            if bad:
                sys.exit("DITOLAK:\n- " + "\n- ".join(dict.fromkeys(bad)))
            print("Lolos pemeriksaan otomatis.")
            return

        w, h = size_px(a.size, a.orientation)
        page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=a.scale)
        page.goto(url, wait_until="networkidle")
        page.add_style_tag(content=f":root{{--w:{w}px;--h:{h}px;--u:{min(w, h)}px}} html,body{{margin:0;padding:0}} "
                           f"*{{-webkit-print-color-adjust:exact;print-color-adjust:exact}} "
                           f".canvas{{width:{w}px;height:{h}px;box-sizing:border-box;overflow:hidden;position:relative}} "
                           f".canvas:not(:last-of-type){{break-after:page}}")
        page.add_style_tag(content=font_css() + brand)
        page.evaluate("Promise.all([...document.fonts].map(f => f.load())).then(() => document.fonts.ready)")
        page.emulate_media(media="screen")
        found = page.evaluate(JS, False)
        found.update(page.evaluate(JS_CHECK))
        bad = violations(found, allow)
        if bad:
            browser.close()
            sys.exit("DITOLAK, tidak ada file yang diekspor:\n- " + "\n- ".join(bad))
        if found["small"]:
            print(f"PERINGATAN huruf terlalu kecil: {sorted(set(found['small']))[:6]}")
        if found["unchecked"]:
            print(f"CEK MANUAL kontras (teks di SVG atau di atas gambar): {found['unchecked'][:6]}")
        if source is not None:
            missing = [raw for n, raw in numbers(found["text"]).items() if n not in source]
            print(f"PERINGATAN angka tidak ada di sumber, periksa satu per satu: {missing}" if missing
                  else "Semua angka ditemukan di sumber.")
        canvases = page.locator(".canvas")
        total = canvases.count()
        for fmt in formats:
            if fmt == "pdf":
                page.pdf(path=f"{out}.pdf", width=f"{w}px", height=f"{h}px", print_background=True)
                print(f"{out}.pdf")
                continue
            for i in range(total):
                path = f"{out}{'-' + str(i + 1) if total > 1 else ''}.{fmt}"
                opts = {} if fmt == "png" else {"type": "jpeg", "quality": 94}
                canvases.nth(i).screenshot(path=path, **opts)
                print(path)
        print(f"Ukuran kanvas {w}x{h}px, {total} halaman, skala gambar {a.scale}x")
        browser.close()


if __name__ == "__main__":
    main()
