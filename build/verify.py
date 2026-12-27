#!/usr/bin/env python3
import ast, json, re, subprocess, sys, zipfile, warnings
from pathlib import Path
from urllib.parse import unquote
warnings.filterwarnings("ignore")
import pymupdf
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
errors = []
def check(cond, msg):
    if not cond:
        errors.append(msg)

raw = (SITE / "assets/data.js").read_text()
data = json.loads(raw.split("=",1)[1].strip().rstrip(";"))
for g in data:
    day = g["day"]
    src = ROOT / "build" / f"day-{day:02d}"
    meta = json.loads((src / "meta.json").read_text())
    listed = {f["path"] for f in meta["files"]}
    actual = {p.relative_to(src/"files").as_posix() for p in (src/"files").rglob("*")
              if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"}
    unlisted = sorted(actual-listed)
    links = [g["pdf"], g["zip"], *g["files"], *g.get("videos", [])]
    for f in links:
        p = SITE / unquote(f["href"])
        check(p.is_file() and p.stat().st_size > 0, f"Missing download: {f['href']}")
    for s in g["sections"]:
        for attr, url in re.findall(r'(src|href)="([^"]+)"', s["html"]):
            if url.startswith(("http://","https://","mailto:","#","data:")):
                continue
            p = SITE / unquote(url.split("#")[0])
            check(p.exists(), f"Day {day}: broken {attr} {url}")
    with zipfile.ZipFile(SITE/g["zip"]["href"]) as z:
        check(z.testzip() is None, f"Day {day}: corrupt ZIP")
        names = set(z.namelist())
        for f in actual:
            check(f"ai-sheep-day-{day:02d}/files/{f}" in names, f"Day {day}: ZIP missing {f}")
    pdf = pymupdf.open(SITE/g["pdf"]["href"])
    for i, page in enumerate(pdf):
        check(bool(page.get_text().strip() or page.get_images()), f"Day {day}: empty PDF page {i+1}")
        for b in page.get_text("blocks"):
            x0,y0,x1,y1 = b[:4]
            check(x0 >= -1 and y0 >= -1 and x1 <= page.rect.width+1 and y1 <= page.rect.height+1,
                  f"Day {day}: PDF text outside page {i+1}")
    for p in (src/"files").rglob("*"):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        try:
            if p.suffix == ".json":
                json.loads(p.read_text())
            elif p.suffix == ".py":
                ast.parse(p.read_text())
            elif p.suffix == ".svg":
                ElementTree.parse(p)
            elif p.suffix == ".sh":
                subprocess.run(["bash","-n",str(p)],check=True,capture_output=True)
            elif p.suffix == ".js":
                subprocess.run(["node","--check",str(p)],check=True,capture_output=True)
            elif p.suffix in (".xlsx",".docx"):
                with zipfile.ZipFile(p) as z:
                    check(z.testzip() is None, f"Corrupt {p}")
            elif p.name == "SKILL.md":
                t=p.read_text()
                check(t.startswith("---\n") and "\nname:" in t and "\ndescription:" in t, f"Invalid skill {p}")
        except Exception as e:
            errors.append(f"{p.relative_to(ROOT)}: {e}")
    for v in g.get("videos",[]):
        r=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(SITE/v["href"])],capture_output=True,text=True)
        check(r.returncode==0 and float(r.stdout.strip() or 0)>0, f"Invalid video {v['href']}")
    print(f"Day {day:02d}: {len(actual)} files, {len(pdf)} PDF pages, {len(g.get('videos',[]))} videos" +
          (f", unlisted: {unlisted}" if unlisted else ""))

if "--partial" not in sys.argv:
    check([g["day"] for g in data] == list(range(1,11)), "Expected all 10 days")
if errors:
    print("\n".join(errors))
    sys.exit(1)
print("All checks passed")
