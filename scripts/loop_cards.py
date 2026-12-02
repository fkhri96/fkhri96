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
REVEAL = pathlib.Path("img/more-info-reveal.svg")

# Teks yang HARUS ada di tiap kartu. Kalau layanan mengirim halaman error / kartu kosong,
# kartu lama dipertahankan dan tidak ditimpa snapshot rusak.
MARKERS = {
    "stats": "rank-circle",
    "top-langs": "lang-name",
    "commit-language": "Top Languages by Commit",
    "productive-time": "Commits (UTC",
    "streak": "Current Streak",
}

# Semua kartu + header memakai periode yang sama dan mulai bersamaan saat gambar dimuat,
# jadi animasinya selalu serempak. Kartu muncul -> tahan -> pudar -> mulai lagi dari awal.
PERIOD = 8
REPLAY_ID = "replay-loop"

LOOPING = re.compile(r'(animation(?:-iteration-count)?\s*:[^;{}"]*?)\binfinite\b')


def _blocks(css):
    """Pecah CSS menjadi (prelude, body) tingkat atas; body None untuk teks tanpa kurung kurawal."""
    items, i, n = [], 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j == -1:
            items.append((css[i:], None))
            break
        depth, k = 1, j + 1
        while k < n and depth:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        items.append((css[i:j], css[j + 1 : k - 1]))
        i = k
    return items


def _rename(text, names, suffix):
    for name in names:
        text = re.sub(rf"(?<![\w-]){re.escape(name)}(?![\w-])", f"{name}{suffix}", text)
    return text


def _is_anim(body):
    return re.search(r"animation(-name)?\s*:", body) and not re.search(r"animation\s*:\s*none", body)


def _two_phase_css(css, names):
    """Gandakan keyframes dan aturan animasi jadi fase .p0 / .p1 (nama keyframes beda)."""
    out = []
    for prelude, body in _blocks(css):
        out.append(prelude + ("{" + body + "}" if body is not None else ""))
        head = prelude.strip()
        if body is None or head.startswith("@media") or head.startswith("@supports"):
            continue
        if head.startswith("@keyframes"):
            for phase in (0, 1):
                out.append(_rename(head, names, f"_{phase}") + "{" + body + "}")
        elif _is_anim(body):
            for phase in (0, 1):
                selectors = ",".join(f".p{phase} {sel.strip()}" for sel in head.split(","))
                out.append(selectors + "{" + _rename(body, names, f"_{phase}") + "}")
    return "".join(out)


def wrap_loop(svg):
    """Putar ulang seluruh animasi kartu tiap PERIOD detik.

    GitHub tidak mengizinkan JavaScript di README dan gambar <img> hanya dimuat sekali, jadi
    klik "More Info" tidak bisa me-restart animasi. Triknya: tiap animasi CSS disalin ke dua versi
    dengan nama keyframes berbeda (_0 dan _1), lalu pembungkus bergantian class p0/p1 lewat SMIL.
    Ganti nama animasi = animasi mulai lagi dari awal, lengkap dengan delay per elemen.
    Kartu juga dipudarkan dulu sebelum restart supaya tidak ada lompatan.
    """
    if REPLAY_ID in svg:
        return svg
    names = set(re.findall(r"@keyframes\s+([\w-]+)", svg))

    # animasi yang ditulis inline (style='animation: ...') dipindah ke class supaya bisa digandakan
    extra, counter = [], [0]

    def lift(tag):
        match = re.search(r"""\sstyle=(["'])(.*?)\1""", tag.group(0), re.S)
        if not match:
            return tag.group(0)
        anim = re.search(r"animation\s*:\s*([^;]+);?", match.group(2))
        if not anim or not any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", anim.group(1)) for n in names):
            return tag.group(0)
        counter[0] += 1
        cls = f"ra{counter[0]}"
        extra.append(f".{cls}{{animation:{anim.group(1).strip()}}}")
        cleaned = (match.group(2)[: anim.start()] + match.group(2)[anim.end() :]).strip()
        text = tag.group(0)
        text = text.replace(match.group(0), f" style={match.group(1)}{cleaned}{match.group(1)}" if cleaned else "", 1)
        if re.search(r"""\sclass=(["'])""", text):
            return re.sub(r"""(\sclass=(["']))""", rf"\1{cls} ", text, count=1)
        return text.replace(" ", f' class="{cls}" ', 1)

    if names:
        svg = re.sub(r"<(?!/|!|\?)[^<>]*>", lift, svg)

    def style(match):
        return match.group(1) + _two_phase_css(match.group(2), names) + match.group(3)

    svg = re.sub(r"(<style[^>]*>)(.*?)(</style>)", style, svg, flags=re.S)
    if extra:
        phases = "".join(
            f".p{p} {_rename(rule, names, f'_{p}')}" for p in (0, 1) for rule in extra
        )
        svg = re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + f"<style>{phases}</style>", svg, count=1)

    start = re.search(r"<svg\b[^>]*>", svg)
    end = svg.rfind("</svg>")
    cycle = f'dur="{PERIOD}s" repeatCount="indefinite"'
    replay = (
        f'<animate attributeName="class" calcMode="discrete" values="p0;p1" dur="{PERIOD * 2}s" repeatCount="indefinite"/>'
        f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;0.04;0.9;0.96;1" {cycle}/>'
    )
    return svg[: start.end()] + f'<g id="{REPLAY_ID}" class="p0">' + replay + svg[start.end() : end] + "</g>" + svg[end:]


def compress_sequence(svg):
    """Kartu summary-cards memakai animasi 'sequence' yang bisa >7 detik; padatkan agar muat satu siklus."""
    if "gpsc-" not in svg:
        return svg
    return svg.replace("* 0.336s", "* 0.1s").replace("* 0.098s", "* 0.04s").replace("gpsc-wipe 2.52s", "gpsc-wipe 1.2s")


def make_once(svg):
    if "<svg" not in svg or "</svg>" not in svg:
        raise ValueError("bukan SVG")
    result = svg.replace("calc(100%-100px)", "100%")
    result, stopped = LOOPING.subn(r"\g<1>1", result)
    result = wrap_loop(compress_sequence(result))
    xml.dom.minidom.parseString(result.strip().encode("utf-8"))
    return result.strip(), stopped


def rewrap_local():
    """Bungkus ulang file yang sudah ada tanpa mengunduh (tidak mengubah datanya)."""
    for path in sorted(OUT.glob("*.svg")):
        once, _ = make_once(path.read_text(encoding="utf-8"))
        path.write_text(once, encoding="utf-8")
        print("OK   ", path.stem, "dibungkus ulang")


def wrap_reveal():
    if REVEAL.exists():
        svg = REVEAL.read_text(encoding="utf-8")
        looped = wrap_loop(svg)
        xml.dom.minidom.parseString(looped.strip().encode("utf-8"))
        if looped != svg:
            REVEAL.write_text(looped, encoding="utf-8")
        print("OK    more-info-reveal")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    wrap_reveal()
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
            print("OK   ", name, f"{stopped} loop dihentikan" if stopped else "animasi sekali jalan")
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
