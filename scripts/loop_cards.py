import pathlib
import re
import sys
import urllib.request
import xml.dom.minidom

USER = "fkhri96"
STATS = "https://github-readme-stats-six-pi-24.vercel.app/api"
SUMMARY = "https://github-profile-summary-cards.vercel.app/api/cards"

CARDS = {
    "stats": f"{STATS}?username={USER}&show_icons=true&include_all_commits=true&theme=tokyonight&hide_border=true&title_color=00e5ff&icon_color=06b6d4",
    "top-langs": f"{STATS}/top-langs/?username={USER}&layout=compact&theme=tokyonight&hide_border=true&title_color=00e5ff",
    "commit-language": f"{SUMMARY}/most-commit-language?username={USER}&theme=nord_dark&animation=sequence",
    "productive-time": f"{SUMMARY}/productive-time?username={USER}&theme=nord_dark&utcOffset=7&animation=sequence",
    "streak": f"https://streak-stats.demolab.com?user={USER}&theme=tokyonight&hide_border=true",
}

OUT = pathlib.Path("img/cards")

MARKERS = {
    "stats": "rank-circle",
    "top-langs": "lang-name",
    "commit-language": "Top Languages by Commit",
    "productive-time": "Commits (UTC",
    "streak": "Current Streak",
}

LOOPING = re.compile(r'(animation(?:-iteration-count)?\s*:[^;{}"]*?)\binfinite\b')
SMIL_LOOPING = re.compile(r'repeatCount\s*=\s*(["\'])indefinite\1')


def strip_old_replay_wrapper(svg):
    if 'id="replay-loop"' not in svg:
        return svg
    svg = re.sub(
        r'<g id="replay-loop" class="p0">.*?(<svg|<g|<defs|<style|<rect|<path)',
        r"\1",
        svg,
        count=1,
        flags=re.S,
    )
    svg = re.sub(r"</g>\s*</svg>\s*$", "</svg>", svg)
    return svg


def style_rank_text(svg):
    """Posisikan huruf rank (C) presisi di pusat circle cx=-10 cy=8 dan percantik tampilannya."""
    if "rank-text" not in svg:
        return svg

    svg = svg.replace("translate(-5px, 5px)", "translate(-10px, 8px)")

    def fix_rank_icon(match):
        tag = match.group(0)
        tag = re.sub(r'\s+(?:x|y|dx|dy)="[^"]*"', "", tag)
        return tag.replace("<text", '<text x="0" y="1"', 1)

    svg = re.sub(r'<text[^>]*data-testid="level-rank-icon"[^>]*>', fix_rank_icon, svg)

    custom_css = """
  .rank-text {
    font: 800 28px 'Fira Code', 'JetBrains Mono', 'Segoe UI', system-ui, sans-serif !important;
    fill: #00e5ff !important;
    filter: drop-shadow(0 0 6px rgba(0, 229, 255, 0.45));
  }
</style>"""
    svg = svg.replace("</style>", custom_css, 1)
    return svg


def make_once(svg):
    if "<svg" not in svg or "</svg>" not in svg:
        raise ValueError("bukan SVG")
    result = strip_old_replay_wrapper(svg)
    result = style_rank_text(result)
    result = result.replace("calc(100%-100px)", "100%")
    result, stopped_css = LOOPING.subn(r"\g<1>1", result)
    result, stopped_smil = SMIL_LOOPING.subn(r'repeatCount="1"', result)
    xml.dom.minidom.parseString(result.strip().encode("utf-8"))
    return result.strip(), stopped_css + stopped_smil


def rewrap_local():
    for path in sorted(OUT.glob("*.svg")):
        once, _ = make_once(path.read_text(encoding="utf-8"))
        path.write_text(once, encoding="utf-8")
        print("OK   ", path.stem, "diatur sekali jalan")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if "--offline" in sys.argv:
        rewrap_local()
        return
    failed = []
    for name, url in CARDS.items():
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "profile-cards"})
            with urllib.request.urlopen(request, timeout=60) as response:
                svg = response.read().decode("utf-8")
            if "Something went wrong" in svg or MARKERS[name] not in svg:
                raise ValueError("layanan mengirim kartu error / isinya tidak lengkap")
            once, stopped = make_once(svg)
            (OUT / f"{name}.svg").write_text(once, encoding="utf-8")
            print("OK   ", name, f"{stopped} loop diubah ke 1x" if stopped else "animasi sekali jalan")
        except Exception as error:
            print("GAGAL", name, error)
            failed.append(name)
    missing = [name for name in failed if not (OUT / f"{name}.svg").exists()]
    if missing:
        raise SystemExit(f"Kartu belum pernah berhasil dibuat: {', '.join(missing)}")
    if failed:
        raise SystemExit(f"Kartu gagal diperbarui (data lama dipertahankan): {', '.join(failed)}")


if __name__ == "__main__":
    main()