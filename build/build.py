#!/usr/bin/env python3
import json, re, shutil, subprocess, zipfile, html, sys, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import markdown

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
SITE = ROOT / "site"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SECTIONS = ["Вступление", "Объяснение", "Практика", "Примеры", "Материалы", "Результат"]

PDF_CSS = """
@page{size:A4;margin:16mm 15mm 17mm;@bottom-center{content:counter(page);font-family:Arial;font-size:9pt;color:#777}}
*{box-sizing:border-box}
body{font-family:Arial,Helvetica,sans-serif;font-size:10.5pt;line-height:1.5;color:#222;margin:0}
.cover{height:255mm;background:#171613;color:#f1dfb7;padding:18mm;display:flex;flex-direction:column;break-after:page;overflow:hidden}
.brand{letter-spacing:3px;font-size:11pt}
.cover h1{font-family:"PT Serif",Georgia,serif;font-size:32pt;line-height:1.12;margin:14mm 0 8mm;font-weight:400}
.cover img{width:100%;height:125mm;object-fit:cover;object-position:center 45%;margin-top:auto}
.cover p{font-size:12pt;color:#eee}
h2{font-family:"PT Serif",Georgia,serif;font-size:20pt;margin:20pt 0 8pt;border-bottom:1px solid #cbb58b;padding-bottom:4pt;break-after:avoid}
h2:first-child{margin-top:0}
h3,h4{break-after:avoid;margin:14pt 0 6pt}
h3{font-size:13pt}h4{font-size:11.5pt}
p{margin:6pt 0;orphans:3;widows:3}
pre{background:#f3f0e9;padding:8pt 10pt;white-space:pre-wrap;overflow-wrap:anywhere;font-size:8.5pt;line-height:1.4;border-radius:4px}
code{font-family:Menlo,monospace;font-size:8.7pt;overflow-wrap:anywhere}
table{border-collapse:collapse;width:100%;font-size:9pt;margin:10pt 0}
th,td{border:1px solid #ccc;padding:5pt;text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{background:#eee7d8}tr{break-inside:avoid}
img{max-width:100%;max-height:150mm;object-fit:contain;break-inside:avoid}
.cover img{max-height:125mm}
a{color:#76551e;overflow-wrap:anywhere}
blockquote{margin:10pt 0;padding:6pt 10pt;border-left:3px solid #b9975e;background:#f6f2e9}
li{margin:3pt 0}
"""

def md(text):
    return markdown.markdown(text, extensions=["fenced_code", "tables", "sane_lists"])

def info(path, label):
    return {
        "href": path.relative_to(SITE).as_posix(),
        "label": label,
        "ext": path.suffix.lstrip(".").upper(),
        "size": path.stat().st_size,
    }

def prepare(day):
    src = BUILD / f"day-{day:02d}"
    if not (src / "meta.json").exists():
        return None
    meta = json.loads((src / "meta.json").read_text())
    guide = (src / "guide.md").read_text()
    parts = re.split(r"^## +(.+?)\s*$", guide, flags=re.M)
    titles = [parts[i].strip() for i in range(1, len(parts), 2)]
    if titles != SECTIONS:
        raise SystemExit(f"Day {day}: unexpected sections {titles}")
    out = SITE / "gifts" / f"day-{day:02d}"
    out.mkdir(parents=True, exist_ok=True)
    files_dir = out / "files"
    if files_dir.exists():
        shutil.rmtree(files_dir)
    if (src / "files").exists():
        shutil.copytree(src / "files", files_dir, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store", "*.pyc", "node_modules", ".venv"))
    sections = []
    for i in range(1, len(parts), 2):
        body = md(parts[i+1])
        body = re.sub(r'src="files/', f'src="gifts/day-{day:02d}/files/', body)
        body = re.sub(r'href="files/', f'href="gifts/day-{day:02d}/files/', body)
        body = re.sub(r'<a href="(https?://[^"]+)"', r'<a target="_blank" rel="noopener noreferrer" href="\1"', body)
        sections.append({"id": str((i+1)//2), "title": parts[i].strip(), "html": body})
    files = []
    for f in meta.get("files", []):
        p = files_dir / f["path"]
        if not p.is_file():
            raise SystemExit(f"Day {day}: missing file {p}")
        files.append(info(p, f["label"]))
    return meta, guide, sections, files, out

def make_pdf(item):
    meta, guide, sections, files, out = item
    day = meta["day"]
    body = md(guide)
    body = re.sub(r'src="files/', lambda m: 'src="' + (out / "files").as_uri() + '/', body)
    doc = f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>{html.escape(meta['title'])}</title><style>{PDF_CSS}</style></head><body>
    <section class="cover"><div class="brand">AI SHEEP ADVENT · ДЕНЬ {day:02d}</div>
    <h1>{html.escape(meta['title'])}</h1><p>{html.escape(meta['summary'])}</p><p>Время: {html.escape(meta['time'])}</p>
    <img src="{(SITE/'assets/cover.jpg').as_uri()}"></section>
    {body}</body></html>"""
    pdf = out / f"ai-sheep-day-{day:02d}.pdf"
    if "--skip-pdf" not in sys.argv or not pdf.exists():
        with tempfile.TemporaryDirectory() as td:
            h = Path(td) / "guide.html"
            h.write_text(doc)
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            f"--user-data-dir={td}/chrome", f"--print-to-pdf={pdf}", h.as_uri()],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    videos = []
    vf = out / "videos.json"
    if vf.exists():
        videos = json.loads(vf.read_text())
    zpath = out / f"ai-sheep-day-{day:02d}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for v in videos:
            vp = SITE / v["href"]
            z.write(vp, f"ai-sheep-day-{day:02d}/videos/" + vp.name, compress_type=zipfile.ZIP_STORED)
        prefix = f"ai-sheep-day-{day:02d}/"
        z.write(pdf, prefix + pdf.name)
        z.writestr(prefix + "README.md", f"# {meta['title']}\n\n" + guide)
        fd = out / "files"
        if fd.exists():
            for p in sorted(fd.rglob("*")):
                if p.is_file():
                    z.write(p, prefix + "files/" + p.relative_to(fd).as_posix())
    return {
        "day": day, "short": meta["short"], "title": meta["title"], "time": meta["time"],
        "summary": meta["summary"], "sections": sections, "files": files,
        "pdf": info(pdf, "PDF-инструкция"), "zip": info(zpath, "Полный набор подарка"),
        "videos": videos,
    }

def main():
    items = [x for d in range(1, 11) if (x := prepare(d))]
    if len(items) != 10 and "--partial" not in sys.argv:
        raise SystemExit(f"Only {len(items)} days prepared")
    with ThreadPoolExecutor(max_workers=4) as ex:
        data = list(ex.map(make_pdf, items))
    (SITE / "assets" / "data.js").write_text("window.ADVENT = " + json.dumps(data, ensure_ascii=False) + ";\n")
    print("Built", len(data), "days")

if __name__ == "__main__":
    main()
