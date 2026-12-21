# Product demo film

Build a local HTML preview and two silent H.264 movies from one JSON edit. The sample follows a fictional walking planner through adding a stop, reordering a route, tracing the walk and sharing it. Canvas code draws every screen, including the map. The [repository MIT license](../../LICENSE) covers the code and sample. External tools and any content you supply keep their own terms.

Use Python 3.12, an installed Chrome or Chromium, FFmpeg with libx264 and ffprobe. Run the following from this directory in a virtual environment. Set `CHROME_PATH` if necessary. No browser download, account, network connection or music software is needed after setup.

```sh
python -m pip install -r requirements.txt
python -m unittest -v test_film
python film.py render --out out/launch
```

| Folder | Dimensions | Frames at 60 fps | Duration |
| --- | --- | ---: | ---: |
| 16x9 | 1920 × 1080 | 1980 | 33 s |
| 9x16 | 1080 × 1920 | 1080 | 18 s |

Each aspect folder must start empty. It receives `film.html`, `timeline.json`, `picture.mp4` and `report.json`. Use `--format 9x16` for one cut or `python film.py build sample.json --out out/preview` for just the HTML and timeline. Click to pause and resume the preview. After `await window.ready`, call `window.setFrame(150)` to stop on a particular frame.

## Change the edit

Copy [sample.json](sample.json) and pass its path after `build` or `render`. Supply a product, trip, four stops and a list of scenes. Each scene includes a view, a title of up to two lines, one detail line and two frame counts in landscape and portrait order. Keep the totals above and give each scene at least 60 frames per cut. The sample's six views illustrate a route planner.

For other products, replace any scene with a `screen` view. Provide a separate PNG for each aspect. The files must live under the manifest directory. Each must be static, without EXIF, up to 12 MB and 16 megapixels. The exporter embeds pixels offline, records a hash in the timeline and fits the capture into the demo window. Use your own cleared screenshots and review their contents.

```json
{
  "view": "screen",
  "title": "Review the plan.",
  "detail": "Compare the two drafts.",
  "frames": [300, 150],
  "png": {"16x9": "wide.png", "9x16": "tall.png"}
}
```

## Inspect the silent picture

```sh
python film.py verify out/launch/16x9/picture.mp4 --format 16x9
```

The stage accepts only `--watermark none`. The renderer compares reverse seeks to sequential frames. Verification checks BT.709 tags, size, frame count, duration and every decoded frame. It rejects fluorescent yellow-green pixels, blank frames and unexpected content in the reserved paper margins. The top and bottom 5% and outer 2.5% on each side are reserved, allowing ten RGB levels for compression. These checks cannot identify credits already drawn inside a custom screenshot. Inspect each scene and listen to any final mix.

## Optional soundtrack on locked picture

The music tests synthesize samples in memory. They need no sound bank, browser or mixer. Pick one scoring route and a new destination. Each starts with a verified silent cut.

```sh
python -m unittest -v test_music
python film.py rescore out/launch/16x9/picture.mp4 --format 16x9 --synth --out out/score.mp4
python film.py verify out/score.mp4 --format 16x9 --reference out/launch/16x9/picture.mp4
python film.py rescore out/launch/9x16/picture.mp4 --format 9x16 --track music.wav --out out/short.mp4
```

Use a track matching the exact edit duration. The tool checks the decoded 48 kHz stereo signal for length, silence, clipping and nonfinite values. It encodes AAC and uses `-c:v copy`. The mixed file is released only when its elementary stream hash and ordered packet proof match the original, including timing, codec configuration and packet flags.

To opt into local ReelCue, set `REELCUE_HOME` and optionally `REELCUE_PYTHON`. Replace `--synth` with `--reelcue-stems path/to/stems` for a prepared project. The adapter runs the installation's `scripts/cue.py finish` on the silent picture and stems, then takes the resulting `full.wav` through the same validation and mux. This mode needs your own configured local installation and cleared inputs.
