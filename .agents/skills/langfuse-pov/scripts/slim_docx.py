#!/usr/bin/env python3
"""Write a smaller copy of a rendered POV .docx for upload to Google Drive.

The Drive connector takes the whole file inline as base64, so size matters. python-docx's
default template carries ~28 KB of parts the POV never uses (stylesWithEffects, latent styles,
160+ unused style definitions, a thumbnail, customXml). This copy drops them and keeps every
style the document references, plus their parents and the defaults. Content and layout are
unchanged. Never upload or hand-edit the rendered .docx itself; slim a copy.

    python slim_docx.py <rendered.docx> <out.docx>

Exit codes: 0 ok, 2 usage.
"""
import re
import sys
import zipfile
from pathlib import Path

DROP = {"word/stylesWithEffects.xml", "docProps/thumbnail.jpeg"}


def slim_styles(styles, used):
    styles = re.sub(r"<w:latentStyles.*?</w:latentStyles>", "", styles, flags=re.S)
    blocks = re.findall(r"<w:style .*?</w:style>", styles, flags=re.S)
    if not blocks:
        return styles
    head = styles.split("<w:style ", 1)[0]
    tail = styles[styles.rfind("</w:style>") + len("</w:style>"):]
    by_id = {re.search(r'w:styleId="([^"]+)"', b).group(1): b for b in blocks}
    keep = set(used) | {k for k, b in by_id.items() if 'w:default="1"' in b}
    grew = True
    while grew:
        grew = False
        for k in list(keep):
            for ref in re.findall(r'<w:(?:basedOn|link|next) w:val="([^"]+)"', by_id.get(k, "")):
                if ref in by_id and ref not in keep:
                    keep.add(ref)
                    grew = True
    return head + "".join(b for k, b in by_id.items() if k in keep) + tail


def main():
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    with zipfile.ZipFile(src) as z:
        parts = {n: z.read(n) for n in z.namelist()}

    drop = DROP | {n for n in parts if n.startswith("customXml/")}
    body = "".join(parts[n].decode() for n in parts if n.startswith("word/") and n.endswith(".xml")
                   and n not in ("word/styles.xml", "word/stylesWithEffects.xml"))
    used = set(re.findall(r'w:(?:pStyle|rStyle|tblStyle) w:val="([^"]+)"', body))

    out = {}
    for name, data in parts.items():
        if name in drop:
            continue
        if name == "[Content_Types].xml":
            data = re.sub(rb'<Override[^>]*PartName="/(?:word/stylesWithEffects\.xml|docProps/thumbnail\.jpeg|customXml/[^"]*)"[^>]*/>',
                          b"", data)
        elif name == "_rels/.rels":
            data = re.sub(rb'<Relationship[^>]*thumbnail[^>]*/>', b"", data)
        elif name == "word/_rels/document.xml.rels":
            data = re.sub(rb'<Relationship[^>]*Target="(?:stylesWithEffects\.xml|\.\./customXml/[^"]*)"[^>]*/>', b"", data)
        elif name == "word/styles.xml":
            data = slim_styles(data.decode(), used).encode()
        out[name] = data

    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        # [Content_Types].xml first, as Word expects.
        for name in sorted(out, key=lambda n: n != "[Content_Types].xml"):
            z.writestr(name, out[name])
    print(f"{src.stat().st_size:,} bytes -> {dst.stat().st_size:,} bytes: {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
