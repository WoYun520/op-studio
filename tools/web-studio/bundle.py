"""Validate the business input and publish a replaceable, self-contained static tree."""

import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from fontTools.ttLib import TTFont
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEMPLATE = "saas-flagship-launch"
FONTS = ("DMSans", "JetBrainsMono")
MARKER = "web-studio/static-v1"


def require(value, message):
    if not value:
        raise ValueError(message)


def strings(obj, *keys):
    for key in keys:
        require(
            isinstance(obj.get(key), str) and obj[key].strip(),
            f"Missing text for {key}",
        )


def texts(seq, count):
    require(
        isinstance(seq, list)
        and len(seq) == count
        and all(isinstance(t, str) and t.strip() for t in seq),
        f"Expected {count} nonempty strings",
    )


def validate(brief):
    require("size" not in brief, "Image size is measured by the builder")
    require(brief["template"] == TEMPLATE, f"Expected {TEMPLATE}")
    strings(
        brief,
        "brand",
        "edition",
        "title",
        "pitch",
        "cta",
        "access",
        "dialog",
        "mark",
        "slug",
    )
    require(
        re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", brief["slug"]), "Invalid deployment slug"
    )
    require(brief["artwork"] in ("generated", "local"), "Unknown artwork source")
    labels = brief["ui"]
    strings(
        labels,
        *[
            "main",
            "product",
            "compare",
            "pricing",
            "faq",
            "seeEdit",
            "workbench",
            "workflow",
            "output",
            "billing",
            "month",
            "year",
            "save",
            "plan",
            "unit",
            "perMonth",
            "annualRate",
            "currency",
            "custom",
            "customHint",
            "contact",
            "request",
            "questions",
            "back",
            "dismiss",
            "email",
            "org",
            "invalidEmail",
            "invalidOrg",
            "prepare",
            "privacy",
            "ready",
            "unsent",
            "emailHint",
            "localHint",
            "download",
            "send",
            "edit",
            "draftFile",
        ],
    )
    require(
        labels["annualRate"].count("{total}") == 1, "Annual rate must include {total}"
    )
    require(
        re.fullmatch(r"[a-zA-Z0-9_-]+\.txt", labels["draftFile"]),
        "Invalid draft filename",
    )
    inbox = brief["inbox"]
    require(
        inbox is None or re.fullmatch(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", inbox),
        "Invalid inbox",
    )
    texts(brief["heading"], 2)
    texts(brief["close"], 2)
    require(brief["sources"], "Provide asset credits")
    texts(brief["sources"], len(brief["sources"]))
    modes = brief["workflows"]
    require(len(modes) == 3, "Expected three workflows")
    for mode in modes:
        strings(
            mode,
            "file",
            "format",
            "label",
            "detail",
            "metric",
            "focus",
            "spec",
            "image",
            "alt",
        )
        x, y, w, h = mode["selection"]
        require(
            all(type(v) in (float, int) and 0 <= v <= 100 for v in [x, y, w, h])
            and w * h > 0
            and x + w <= 100
            and y + h <= 100,
            "Selection must fit in the image",
        )
    pair = brief["compare"]
    texts(pair["heading"], 2)
    strings(pair, "intro", "note")
    require(len(pair["variants"]) == 2, "Expected matched exports")
    for variant in pair["variants"]:
        strings(variant, "file", "image", "link", "state", "caption", "label", "alt")
    pricing = brief["pricing"]
    strings(pricing, "heading", "note")
    require(len(pricing["plans"]) == 3, "Expected three plans")
    texts(pricing["features"], 3)
    require(
        type(pricing["discount"]) is int and 0 < pricing["discount"] < 100,
        "Invalid annual discount",
    )
    for i, p in enumerate(pricing["plans"]):
        strings(p, "name")
        texts(p["features"], len(pricing["features"]))
        usd = p["monthly"]
        require(
            (usd is None and i == 2) or (type(usd) is int and 0 < usd < 1_000_000),
            "Expected positive whole USD or a custom third plan",
        )
    require(brief["questions"], "Missing FAQ")
    for qa in brief["questions"]:
        texts(qa, 2)


def read_brief(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        validate(data)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"Malformed site brief ({exc})") from exc
    return data


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(folder):
    require(folder.is_dir() and not folder.is_symlink(), "Invalid deployment directory")
    files = {}
    for path in sorted(folder.rglob("*")):
        require(not path.is_symlink(), f"Symlinks are not deployable: {path.name}")
        if path.is_file():
            files[path.relative_to(folder).as_posix()] = digest(path)
    return files


def media(brief, base, assets):
    require(not base.is_symlink(), "Use a local media directory")

    def copy(name, is_image=True):
        require(
            re.fullmatch(r"[\w-]+\.(?:webp|png|jpg|jpeg|op)", name, re.ASCII),
            "Expected a local image or .op basename",
        )
        source = base / name
        require(
            not source.is_symlink() and source.is_file(), f"Missing local asset {name}"
        )
        if name.endswith(".op"):
            document = json.loads(source.read_bytes())
            require(
                not is_image and isinstance(document, dict) and "children" in document,
                "Invalid .op sample",
            )
        else:
            with Image.open(source) as img:
                size = img.size
                require(
                    img.format in {"PNG", "WEBP", "JPEG"} and not img.getexif(),
                    "Use stripped PNG, WebP or JPEG assets",
                )
                # EXIF lookup can consume the PNG decoder. Verify a fresh stream.
            with Image.open(source) as img:
                img.verify()
        shutil.copyfile(source, assets / name)
        if is_image:
            return size

    copy(brief["mark"])
    for mode in brief["workflows"]:
        w, h = copy(mode["image"])
        require(w * 9 == h * 16, "Supply 16:9 workflow captures")
    sizes = set()
    for view in brief["compare"]["variants"]:
        sizes.add(copy(view["image"]))
        copy(view["file"], False)
    require(len(sizes) == 1, "Comparison exports need identical dimensions")
    return sizes.pop()


def render(brief, base, dest):
    assets = dest / "assets"
    assets.mkdir(parents=True)
    if brief["artwork"] == "generated":
        from artwork import generate

        names = generate(assets)
        used = {brief["mark"], *(m["image"] for m in brief["workflows"])}
        for variant in brief["compare"]["variants"]:
            used.update((variant["image"], variant["file"]))
        require(used == names, "Use the generated filenames or select local media")
        require(
            brief["mark"] == "petals.svg"
            and {m["image"] for m in brief["workflows"]}
            == {"folds.svg", "orbit.svg", "fans.svg"}
            and {v["image"] for v in brief["compare"]["variants"]}
            == {"coast-red.svg", "coast-blue.svg"},
            "Incorrect generated artwork roles",
        )
        size = (1440, 900)
    else:
        size = media(brief, base, assets)
    for name in FONTS:
        src = ROOT / "crates/op-host-desktop/assets/fonts" / f"{name}-VF.ttf"
        with TTFont(src, recalcTimestamp=False) as font:
            font.flavor = "woff2"
            font.save(assets / f"{name}.woff2")
        license_name = f"OFL-{name.lower()}.txt"
        shutil.copyfile(
            ROOT / "packaging/shared/fonts" / license_name, assets / license_name
        )
    for file in ["style.css", "studio.js"]:
        shutil.copyfile(HERE / "static" / file, assets / file)
    env = Environment(
        loader=FileSystemLoader(HERE / "static"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    html = env.get_template("index.html").render(**brief, size=size)
    (dest / "index.html").write_text(html, encoding="utf-8")
    route = (
        "The draft offers a mail link to the configured inbox. The visitor must send it."
        if brief["inbox"]
        else "The form prepares a local text download. No lead is transmitted. Set inbox in the brief to an approved address and rebuild for a mail link."
    )
    (dest / "README-deploy.md").write_text(
        f"""# {brief["brand"]} {brief["edition"]}

Generated by {MARKER}

Serve this directory as the public root or extract the zip directly into it.
Cloudflare Pages, Netlify and Vercel can serve these files with no build step.
For Nginx keep index.html at the root and enable the standard MIME types.
For an offline check run `python3 -m http.server 8080 --bind 127.0.0.1` here.
Open http://127.0.0.1:8080/ in Chrome. Keep assets/ together with the HTML.

{route}
Review offer terms, rights, privacy copy and the contact route before public use.
{brief["pricing"]["note"]}
This package contains no API keys, analytics, payment processing or booking service.
Font licenses and asset credits are included under assets/.
""",
        encoding="utf-8",
    )
    credits = (
        "# Asset provenance\n\n"
        + "\n\n".join(brief["sources"])
        + (
            "\n\nDM Sans and JetBrains Mono come from crates/op-host-desktop/assets/fonts. "
            "They are packaged as local WOFF2 with the accompanying SIL OFL notices.\n"
        )
    )
    (assets / "credits.md").write_text(credits, encoding="utf-8")
    return credits


def build(path, out):
    brief = read_brief(path)
    out.mkdir(parents=True, exist_ok=True)
    target = out / "deploy-bundle"
    require(not target.is_symlink(), "Refusing to replace a symlink")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        record = out / "build.json"
        require(
            record.is_file()
            and inventory(target) == json.loads(record.read_text()).get("files"),
            "Deployment contains unmanaged changes. Choose a fresh output directory.",
        )
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        staging = Path(tmp) / "public"
        credits = render(brief, path.parent / "media", staging)
        files = inventory(staging)
        backup = Path(tmp) / "previous"
        if target.exists():
            target.rename(backup)
        try:
            staging.rename(target)
        except OSError:
            if backup.exists():
                backup.rename(target)
            raise
    report = {
        "generator": MARKER,
        "slug": brief["slug"],
        "brief": digest(path),
        "files": files,
    }
    (out / "build.json").write_text(json.dumps(report, indent=2) + "\n")
    table = "\n".join(
        f"- `{sha}`  {name}"
        for name, sha in files.items()
        if name.startswith("assets/")
    )
    (out / "sources.md").write_text(
        credits + "\n## Deployed SHA-256\n\n" + table + "\n"
    )
    return target


def export(out):
    target = out / "deploy-bundle"
    build_info = json.loads((out / "build.json").read_text())
    audit = json.loads((out / "web-audit.json").read_text())
    files = inventory(target)
    require(
        audit["passed"] and files == build_info["files"] == audit["files"],
        "Rebuild and audit this exact deployment before export",
    )
    slug = build_info["slug"]
    require(re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", slug), "Invalid slug")
    archive = out / f"{slug}-deploy-bundle.zip"
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        new = Path(tmp) / "release.zip"
        with ZipFile(new, "w") as z:
            for name in files:
                info = ZipInfo(name, (2000, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                z.writestr(
                    info,
                    (target / name).read_bytes(),
                    compress_type=ZIP_DEFLATED,
                    compresslevel=9,
                )
        with ZipFile(new) as z:
            require(
                z.testzip() is None
                and all(
                    hashlib.sha256(z.read(n)).hexdigest() == sha
                    for n, sha in files.items()
                ),
                "Zip verification failed",
            )
        new.replace(archive)
    return archive
