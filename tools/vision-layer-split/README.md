# Vision layer split

This optional tool uses Apple Vision on macOS 14 or later. Processing is local,
with no upload, API key or paid inference. Source photos stay on the machine.
Use material you have permission to process and share.

Install Python 3.11+ and the Xcode command line tools. From this directory,
install the Python requirements in a virtual environment once. Create a test
image with the bundled drawing code or supply your own PNG or JPEG.

```sh
python -m pip install -r requirements.txt
python sample.py mug.png
python split.py mug.png --title Form --out results
python -m unittest -v test_split
xcrun swiftc -swift-version 6 -strict-concurrency=complete -warnings-as-errors -typecheck Foreground.swift
```

The Python plane, title, contrast and board checks also run on non-Mac systems.
Only the native Vision test skips there. The last command uses a Swift 6
toolchain. The runtime also supports older compilers with the macOS 14 SDK.
A segmentation failure stops the job without manufacturing a subject.

## Outputs

Pass multiple files with distinct stems. Repeat `--title` once per image or
supply one title for the batch. Use `--max-edge 2400` to reduce large images
after EXIF rotation. Each input needs a fresh target under the output directory.

The four full-size RGBA PNG planes stack in numeric order.

1. Background extrapolated from visible colors and defocused.
2. Feathered mist with a measured minimum text contrast of 4.5 to 1.
3. The headline on transparent pixels.
4. The foreground with partial edges and cleared color under zero alpha.

`layers.op` replaces the third plane with editable text. The Pillow composite
is `composite-preview.png`. The optional native render is `op-preview.png`.
These two previews are separate from the four planes. Font metrics may differ
between renderers. Inspect edges and recheck contrast after editing. The soft
background approximates hidden colors. It cannot restore hidden objects.

`layers.json` records the macOS version, method, instance count, ordered layers,
source and output hashes, coverage counts and contrast. Both `bbox` and
`safeTextZone` are [x, y, width, height] in output pixels from the upper left.
Vision results can vary between releases.

## Local configuration

Choose a local font file with `--font` or `VISION_FONT`. The default probes
installed fonts for Latin or CJK. The editable file references the family
name, so install that family on the target machine as well.

For the additional OP Studio preview, build the public binaries from the
repository root with `cargo build -p op-cli -p op-host-web-server`.
Choose `--renderer op` to require the native preview or `--renderer pillow` to
omit it. The default `auto` uses the binaries when available. Supply `--op`
and `--op-server`, set `OP_BIN` and `OP_HOST_WEB_SERVER`, or put both in
`OP_BIN_DIR`. Otherwise the tool checks the sibling directory, Cargo targets
and PATH. The renderer starts a temporary loopback instance for a copy of
the document. It uses separate HOME and temporary directories.

See [NOTICE](NOTICE) and the full Craft Flow MIT notice in
[Foreground.swift](Foreground.swift).
