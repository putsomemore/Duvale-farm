#!/usr/bin/env python3
"""Build the Duvale Priory site for going live.

    python3 build.py          build into dist/
    python3 build.py --serve  build, then preview dist/ at http://localhost:4000

What it does (the source pages are never changed):
  * compiles Tailwind into one small CSS file instead of the in-browser CDN script
  * copies only the photos the pages use, shrunk and recompressed, into img/
  * rewrites links to clean addresses (/duvale-barn rather than duvale-barn.html)
  * adds robots.txt, sitemap.xml, _redirects and _headers from deploy/

Needs only Python 3 and macOS's built-in `sips`. The Tailwind compiler is
downloaded once into .tools/.
"""
import http.server, os, re, shutil, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / 'dist'
TOOLS = ROOT / '.tools'
ASSETS = ROOT / 'brand assets'
PAGES = ['index.html', 'duvale-barn.html', 'orchard-barn.html', 'duvale-priory.html', 'weddings.html', 'small-weddings.html',
         'company-retreats.html', 'menus.html', 'duvale-updates.html', 'privacy.html']
CLEAN = {'index.html': '/', 'duvale-barn.html': '/duvale-barn', 'orchard-barn.html': '/orchard-barn',
         'duvale-priory.html': '/duvale-priory', 'weddings.html': '/weddings', 'small-weddings.html': '/small-weddings',
         'company-retreats.html': '/company-retreats', 'menus.html': '/menus', 'duvale-updates.html': '/duvale-updates',
         'privacy.html': '/privacy'}
TW_VERSION = 'v3.4.17'
MAX_PX, QUALITY, MIN_BYTES = 2000, 72, 250_000


def tailwind_bin():
    TOOLS.mkdir(exist_ok=True)
    exe = TOOLS / f'tailwindcss-{TW_VERSION}'
    if not exe.exists():
        arch = 'arm64' if os.uname().machine == 'arm64' else 'x64'
        url = f'https://github.com/tailwindlabs/tailwindcss/releases/download/{TW_VERSION}/tailwindcss-macos-{arch}'
        print(f'Downloading Tailwind {TW_VERSION}…')
        # curl uses the Mac's own certificates; python.org's Python often has none set up.
        tmp = exe.with_suffix('.part')
        subprocess.run(['curl', '-fsSL', '-o', str(tmp), url], check=True)
        tmp.rename(exe)
        exe.chmod(0o755)
    return exe


def build_css(src_html):
    m = re.search(r'tailwind\.config = (\{.*?\n\})\s*;?\s*</script>', src_html, re.S)
    if not m:
        sys.exit('Could not find tailwind.config in index.html')
    TOOLS.mkdir(exist_ok=True)
    cfg = TOOLS / 'tailwind.config.js'
    content = ', '.join(f"'{(ROOT / p).as_posix()}'" for p in PAGES) + f", '{(ROOT / 'js').as_posix()}/*.js'"
    cfg.write_text(f'const c = {m.group(1)};\nmodule.exports = {{ ...c, content: [{content}] }};\n')
    inp = TOOLS / 'input.css'
    inp.write_text('@tailwind base;\n@tailwind components;\n@tailwind utilities;\n')
    out = DIST / 'assets' / 'site.css'
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(tailwind_bin()), '-c', str(cfg), '-i', str(inp), '-o', str(out), '--minify'],
                   check=True, capture_output=True)
    print(f'CSS        assets/site.css  {out.stat().st_size // 1024} KB')


def transform_html(s):
    # Tailwind CDN + its inline config -> compiled stylesheet
    s = s.replace('<script src="https://cdn.tailwindcss.com"></script>', '<link rel="stylesheet" href="/assets/site.css">')
    s = re.sub(r'<script>\s*tailwind\.config = \{.*?\n\}\s*;?\s*</script>\n?', '', s, flags=re.S)
    # Photos live at /img/ on the live site
    s = s.replace('brand%20assets/', '/img/').replace('brand assets/', '/img/')
    s = s.replace('https://www.duvalepriory.co.uk//img/', 'https://www.duvalepriory.co.uk/img/')
    s = re.sub(r'(["\'(])/img/', r'\1/img/', s)
    s = s.replace('"js/enquiry.js"', '"/js/enquiry.js"')
    # Clean page addresses
    for f, url in CLEAN.items():
        s = re.sub(rf'href="{re.escape(f)}(#[^"]*)?"',
                   lambda m: f'href="{(url.rstrip("/") + m.group(1)) if m.group(1) else url}"', s)
    return s


def used_images(texts):
    blob = urllib.parse.unquote('\n'.join(texts))
    for path in ASSETS.rglob('*'):
        if path.is_file() and not path.name.startswith('.') and path.name in blob:
            yield path


def copy_image(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    if src.suffix.lower() in ('.jpg', '.jpeg') and src.stat().st_size > MIN_BYTES:
        subprocess.run(['sips', '-Z', str(MAX_PX), '-s', 'formatOptions', str(QUALITY), str(dst)],
                       check=True, capture_output=True)
        if dst.stat().st_size >= src.stat().st_size:
            shutil.copy2(src, dst)


def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    sources = {p: (ROOT / p).read_text() for p in PAGES}
    js = {p.name: p.read_text() for p in (ROOT / 'js').glob('*.js')}
    build_css(sources['index.html'])

    for name, s in sources.items():
        (DIST / name).write_text(transform_html(s))
    shutil.copytree(ROOT / 'js', DIST / 'js')
    for f in (ROOT / 'deploy').iterdir():
        shutil.copy2(f, DIST / f.name)

    before = after = n = 0
    for src in used_images(list(sources.values()) + list(js.values())):
        dst = DIST / 'img' / src.relative_to(ASSETS)
        copy_image(src, dst)
        before += src.stat().st_size; after += dst.stat().st_size; n += 1
    print(f'Images     {n} files  {before / 1e6:.1f} MB -> {after / 1e6:.1f} MB')

    leftovers = [p for p in DIST.glob('*.html') if 'brand%20assets' in p.read_text() or 'cdn.tailwindcss' in p.read_text()]
    if leftovers:
        sys.exit(f'Build check failed, old paths remain in: {", ".join(p.name for p in leftovers)}')
    total = sum(f.stat().st_size for f in DIST.rglob('*') if f.is_file())
    print(f'Done       dist/  {total / 1e6:.1f} MB in all')


class CleanURLHandler(http.server.SimpleHTTPRequestHandler):
    """Serves /duvale-barn from duvale-barn.html, as Netlify and Cloudflare Pages do."""
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(DIST), **k)

    def translate_path(self, path):
        p = super().translate_path(path)
        if not os.path.exists(p) and os.path.exists(p + '.html'):
            return p + '.html'
        return p


if __name__ == '__main__':
    build()
    if '--serve' in sys.argv:
        print('Preview at http://localhost:4000 (Ctrl+C to stop)')
        http.server.ThreadingHTTPServer(('127.0.0.1', 4000), CleanURLHandler).serve_forever()
