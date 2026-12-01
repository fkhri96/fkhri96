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

SECONDS = 8
OUT = pathlib.Path("img/cards")
MARKERS = {"stats": "rank-circle", "top-langs": "lang-name", "streak": "Current Streak"}

KEYFRAMES = re.compile(r"@keyframes\s+([\w-]+)\s*\{((?:[^{}]*\{[^{}]*\})*)\s*\}")
FRAME = re.compile(r"([^{}]+)\{([^{}]*)\}")


def parse_frames(body):
    frames = []
    for selectors, declarations in FRAME.findall(body):
        for selector in selectors.split(","):
            selector = selector.strip()
            percent = {"from": 0.0, "to": 100.0}.get(selector)
            if percent is None:
                percent = float(selector.rstrip("%"))
            frames.append((percent, declarations.strip()))
    return sorted(frames, key=lambda frame: frame[0])


def looping_keyframes(name, frames, duration):
    ratio = duration / SECONDS
    if ratio >= 0.9:
        raise ValueError(f"animasi {name} lebih lama dari satu putaran")
    steps = [f"{percent * ratio:.3f}%{{{css}}}" for percent, css in frames]
    steps.append(f"90%{{{frames[-1][1]}}}")
    steps.append(f"97%,100%{{{frames[0][1]}}}")
    return f"@keyframes {name}__{round(duration * 1000)}{{{''.join(steps)}}}"


def loop_css(svg):
    svg = svg.replace("calc(100%-100px)", "100%")
    keyframes = {name: parse_frames(body) for name, body in KEYFRAMES.findall(svg)}
    if not keyframes:
        return svg, 0
    created = {}
    names = "|".join(sorted(map(re.escape, keyframes), key=len, reverse=True))
    usage = re.compile(rf"(animation\s*:\s*)({names})\s+(\d*\.?\d+)(ms|s)\b")

    def replace(match):
        prefix, name, number, unit = match.groups()
        duration = float(number) / (1000 if unit == "ms" else 1)
        key = f"{name}__{round(duration * 1000)}"
        created[key] = looping_keyframes(name, keyframes[name], duration)
        return f"{prefix}{key} {SECONDS}s infinite"

    svg, count = usage.subn(replace, svg)
    if count:
        style = f"<style>{''.join(created.values())}</style>"
        last = svg.rfind("</svg>")
        svg = svg[:last] + style + svg[last:]
    return svg, count


def wrap_fade(svg):
    start = re.search(r"<svg\b[^>]*>", svg)
    end = svg.rfind("</svg>")
    timing = f'dur="{SECONDS}s" repeatCount="indefinite"'
    replay = (
        f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.1;0.92;1" {timing}/>'
        f'<animateTransform attributeName="transform" type="translate" values="0 10;0 0;0 0" keyTimes="0;0.12;1" {timing}/>'
    )
    return svg[: start.end()] + "<g>" + svg[start.end() : end] + replay + "</g>" + svg[end:]


def make_loop(svg):
    if "<svg" not in svg or "</svg>" not in svg:
        raise ValueError("bukan SVG")
    result, count = loop_css(svg)
    if not count:
        result = wrap_fade(svg)
    xml.dom.minidom.parseString(result.strip().encode("utf-8"))
    return result.strip(), count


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
            looped, count = make_loop(svg)
            (OUT / f"{name}.svg").write_text(looped, encoding="utf-8")
            print("OK   ", name, f"{count} animasi diulang" if count else "pakai efek muncul berulang")
        except Exception as error:
            print("GAGAL", name, error)
            failed.append(name)
    missing = [name for name in failed if not (OUT / f"{name}.svg").exists()]
    if missing:
        raise SystemExit(f"Kartu belum pernah berhasil dibuat: {', '.join(missing)}")


if __name__ == "__main__":
    main()
