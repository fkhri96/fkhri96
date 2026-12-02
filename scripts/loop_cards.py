import pathlib
import re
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
MARKERS = {"stats": "rank-circle", "top-langs": "lang-name", "streak": "Current Streak"}

LOOPING = re.compile(r'(animation(?:-iteration-count)?\s*:[^;{}"]*?)\binfinite\b')


def wrap_fade(svg):
    start = re.search(r"<svg\b[^>]*>", svg)
    end = svg.rfind("</svg>")
    timing = 'dur="0.8s" begin="0s" repeatCount="1" fill="freeze"'
    reveal = (
        f'<animate attributeName="opacity" values="0;1" {timing}/>'
        f'<animateTransform attributeName="transform" type="translate" values="0 10;0 0" {timing}/>'
    )
    return svg[: start.end()] + "<g>" + svg[start.end() : end] + reveal + "</g>" + svg[end:]


def make_once(svg):
    if "<svg" not in svg or "</svg>" not in svg:
        raise ValueError("bukan SVG")
    result = svg.replace("calc(100%-100px)", "100%")
    result, stopped = LOOPING.subn(r"\g<1>1", result)
    if "@keyframes" not in result and "<animate" not in result:
        result = wrap_fade(result)
    xml.dom.minidom.parseString(result.strip().encode("utf-8"))
    return result.strip(), stopped


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    failed = []
    for name, url in CARDS.items():
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "profile-cards"})
            with urllib.request.urlopen(request, timeout=60) as response:
                svg = response.read().decode("utf-8")
            if "Something went wrong" in svg or MARKERS.get(name, "") not in svg:
                raise ValueError("layanan mengirim kartu error")
            once, stopped = make_once(svg)
            (OUT / f"{name}.svg").write_text(once, encoding="utf-8")
            print("OK   ", name, f"{stopped} loop dihentikan" if stopped else "animasi sekali jalan")
        except Exception as error:
            print("GAGAL", name, error)
            failed.append(name)
    missing = [name for name in failed if not (OUT / f"{name}.svg").exists()]
    if missing:
        raise SystemExit(f"Kartu belum pernah berhasil dibuat: {', '.join(missing)}")


if __name__ == "__main__":
    main()