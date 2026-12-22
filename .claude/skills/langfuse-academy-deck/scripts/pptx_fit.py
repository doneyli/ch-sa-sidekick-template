#!/usr/bin/env python3
"""Rough text-fit check for the generated .pptx files.

Google Slides never shrinks text to fit, and this machine usually lacks the brand fonts, so a local
render cannot prove the Google copy fits. This estimates each text box's wrapped height from its
font sizes (Inter ~0.54 em per character, Geist Mono 0.6 em) and flags boxes that would spill.
It is deliberately a little pessimistic: a flag means "give that box more room or fewer words".

usage: pptx_fit.py <deck.pptx> [...]      exit 0 = nothing flagged, 1 = possible overflow
"""
import sys, re, zipfile, math
from xml.dom import minidom
EMU = 914400
def est(paras, width_pt):
    h = 0
    for runs, after in paras:
        if not runs: h += 12; continue
        size = max(sz for _, sz, _ in runs)
        line_w = 0; lines = 1
        for text, sz, mono in runs:
            f = 0.6 if mono else 0.54
            for word in re.split(r'(\s+)', text):
                w = len(word) * sz * f
                if line_w + w > width_pt and line_w > 0 and word.strip():
                    lines += 1; line_w = w
                else:
                    line_w += w
        h += lines * size * 1.21 + after
    return h
total = 0
for path in sys.argv[1:]:
    z = zipfile.ZipFile(path)
    names = sorted([n for n in z.namelist() if re.match(r'ppt/slides/slide\d+\.xml$', n)], key=lambda n: int(re.findall(r'\d+', n)[0]))
    flags = []
    for n in names:
        doc = minidom.parseString(z.read(n))
        for sp in doc.getElementsByTagName('p:sp'):
            ext = sp.getElementsByTagName('a:ext'); tx = sp.getElementsByTagName('p:txBody')
            ph = sp.getElementsByTagName('p:ph')
            if not tx: continue
            if ext:
                w = int(ext[0].getAttribute('cx')) / EMU * 72; hh = int(ext[0].getAttribute('cy')) / EMU * 72
            elif ph: w, hh = 12.13 * 72, 1.05 * 72
            else: continue
            paras = []
            for p in tx[0].getElementsByTagName('a:p'):
                runs = []
                for r in p.getElementsByTagName('a:r'):
                    rp = r.getElementsByTagName('a:rPr'); t = ''.join(x.data for x in r.getElementsByTagName('a:t')[0].childNodes) if r.getElementsByTagName('a:t') and r.getElementsByTagName('a:t')[0].firstChild else ''
                    sz = int(rp[0].getAttribute('sz')) / 100 if rp and rp[0].getAttribute('sz') else (30 if ph else 16)
                    lat = rp[0].getElementsByTagName('a:latin') if rp else []
                    mono = bool(lat) and 'Mono' in lat[0].getAttribute('typeface')
                    runs.append((t, sz, mono))
                aft = p.getElementsByTagName('a:spcAft'); after = 0
                if aft and aft[0].getElementsByTagName('a:spcPts'): after = int(aft[0].getElementsByTagName('a:spcPts')[0].getAttribute('val')) / 100
                paras.append((runs, after))
            text = ' '.join(t for rs, _ in paras for t, _, _ in rs).strip()
            if not text: continue
            e = est(paras, w)
            if e > hh * 1.05 and e - hh > 4:
                flags.append(f"  {n.split('/')[-1]}: est {e:.0f}pt > box {hh:.0f}pt  '{text[:60]}'")
    total += len(flags)
    print(path.split('/')[-1], f"{len(flags)} possible overflows")
    if flags:
        print('\n'.join(flags))
sys.exit(1 if total else 0)
