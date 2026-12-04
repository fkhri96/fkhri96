import pathlib
import re
import urllib.request
import xml.dom.minidom

USER = "fkhri96"
STATS = "https://github-readme-stats-six-pi-24.vercel.app/api"
SUMMARY = "https://github-profile-summary-cards.vercel.app/api/cards"

# Info tambahan di kartu stats: review, diskusi, PR yang di-merge
STATS_EXTRA = "reviews,discussions_started,discussions_answered,prs_merged,prs_merged_percentage"

CARDS = {
    "stats": (
        f"{STATS}?username={USER}&show_icons=true&include_all_commits=true&count_private=true"
        f"&show={STATS_EXTRA}&theme=tokyonight&hide_border=true&title_color=00e5ff&icon_color=06b6d4"
    ),
    "top-langs": (
        f"{STATS}/top-langs/?username={USER}&layout=compact&langs_count=8"
        f"&theme=tokyonight&hide_border=true&title_color=00e5ff"
    ),
    "repos-language": f"{SUMMARY}/repos-per-language?username={USER}&theme=nord_dark",
    "commit-language": f"{SUMMARY}/most-commit-language?username={USER}&theme=nord_dark",
    "productive-time": f"{SUMMARY}/productive-time?username={USER}&theme=nord_dark&utcOffset=7",
    "streak": f"https://streak-stats.demolab.com?user={USER}&theme=tokyonight&hide_border=true",
}

OUT = pathlib.Path("img/cards")

MARKERS = {
    "stats": "rank-circle",
    "top-langs": "lang-name",
    "repos-language": "Top Languages by Repo",
    "commit-language": "Top Languages by Commit",
    "productive-time": "Commits (UTC",
    "streak": "Current Streak",
}

# ---------------------------------------------------------------------------
# Animasi seragam untuk SEMUA kartu:
#   1. Semua animasi bawaan tiap layanan dibuat selesai seketika (durasi 0),
#      jadi elemen langsung ada di posisi/keadaan akhirnya.
#   2. Lalu satu animasi yang sama dipasang di semua kartu:
#      kartu naik + fade-in, disusul teks fade-in. Jalan sekali saja.
# ---------------------------------------------------------------------------
UNIFIED_STYLE = """<style id="u-anim-style">
  #u-anim, #u-anim * { transition: none !important; }
  #u-anim * {
    animation-duration: 0s !important;
    animation-delay: 0s !important;
    animation-iteration-count: 1 !important;
    animation-fill-mode: both !important;
  }
  #u-anim {
    animation: uRise 0.7s cubic-bezier(0.22, 1, 0.36, 1) both !important;
  }
  #u-anim text {
    animation: uFade 0.6s ease-out 0.3s both !important;
  }
  @keyframes uRise {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }
  @keyframes uFade { from { opacity: 0; } to { opacity: 1; } }
  @media (prefers-reduced-motion: reduce) {
    #u-anim, #u-anim text { animation: none !important; }
  }
</style>"""

LOOPING = re.compile(r'(animation(?:-iteration-count)?\s*:[^;{}"]*?)\binfinite\b')
SMIL_LOOPING = re.compile(r'repeatCount\s*=\s*(["\'])indefinite\1')
SMIL_TAG = re.compile(r"<(animate|animateTransform|animateMotion|set)\b[^>]*>")
SVG_OPEN = re.compile(r"<svg\b[^>]*>")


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
    """Posisikan huruf rank presisi di pusat circle cx=-10 cy=8 dan percantik tampilannya."""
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
    return svg.replace("</style>", custom_css, 1)


def finish_smil_instantly(svg):
    """Animasi SMIL (<animate> dll.) juga dibuat langsung ke keadaan akhir."""

    def fix(match):
        tag = match.group(0)
        tag = re.sub(r'\s(?:dur|begin)="[^"]*"', "", tag)
        closing = "/>" if tag.endswith("/>") else ">"
        tag = tag[: -len(closing)].rstrip()
        if 'fill="' not in tag:
            tag += ' fill="freeze"'
        return f'{tag} dur="0.001s" begin="0s"{closing}'

    return SMIL_TAG.sub(fix, svg)


def apply_unified_animation(svg):
    if 'id="u-anim"' in svg:
        return svg
    opening = SVG_OPEN.search(svg)
    end = svg.rfind("</svg>")
    if not opening or end == -1:
        raise ValueError("struktur SVG tidak dikenali")
    head = svg[: opening.end()]
    body = svg[opening.end() : end]
    return f'{head}<g id="u-anim">{UNIFIED_STYLE}{body}</g></svg>'


def make_once(svg):
    if "<svg" not in svg or "</svg>" not in svg:
        raise ValueError("bukan SVG")
    result = strip_old_replay_wrapper(svg)
    result = style_rank_text(result)
    result = result.replace("calc(100%-100px)", "100%")
    result, stopped_css = LOOPING.subn(r"\g<1>1", result)
    result, stopped_smil = SMIL_LOOPING.subn(r'repeatCount="1"', result)
    result = finish_smil_instantly(result)
    result = apply_unified_animation(result.strip())
    xml.dom.minidom.parseString(result.encode("utf-8"))
    return result, stopped_css + stopped_smil


def main():
    OUT.mkdir(parents=True, exist_ok=True)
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
            print("OK   ", name, f"({stopped} loop dimatikan)" if stopped else "")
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
