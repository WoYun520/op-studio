# Live cinema deck

Play a six-scene talk in a single offline HTML file or render the talk frame by frame. The [example](examples/monograph.json) uses drawn architecture, glass, paper and metal. All four sounds are synthesized in code. Code and example content use the [repository MIT license](../../LICENSE).

Run in this directory with Node 22.12 or newer, Python 3.12, Chrome or Chromium with WebGL2, FFmpeg with libx264 and ffprobe. Install the Python packages in a virtual environment. The renderer uses an existing browser. Set `CHROME_PATH` when it is outside the search path. External software retains its own license.

```sh
python -m pip install -r requirements.txt
node check-beats.mjs
python -m unittest -v test_render
python render.py --smoke
python render.py examples/monograph.json --out out/talk
python render.py --smoke --silent --out out/muted
```

Choose an empty output directory or omit `--out` to create a temporary one. Smoke mode shortens the talk to 252 frames and also tests the live keys and audio context in Chrome. The full example runs for 20 seconds. The export includes the player, timeline, 1080p60 BT.709 H.264 movie and JSON verification report. The default soundtrack uses 48 kHz stereo PCM for the WAV and AAC in the movie. `--silent` omits the WAV and the movie audio stream.

For the player alone, create a directory and run `node build.mjs examples/monograph.json out/player --silent`. Open `deck.html`. Click or press Space or Right to advance, Left to step back, 1–9 to jump, A to play or pause, M to mute and F for fullscreen. Move the pointer over the lens. Live audio starts only after interaction.

## Edit the talk

Keep one scene per idea. Put visible text in `title` and `caption`, speaker notes in `notes`. Use the six views and five named transitions in the example. Time is measured in frames at 60 fps. Each scene's first beat starts at zero. Further beats must increase and fall after the opening transition. Pick `glass`, `caliper`, `paper` or `overtone`. Each picture frame spans exactly 800 stereo sample frames.

## Replace the frame source

`render.render(script, out, backend=factory)` accepts a context manager factory. The factory receives the HTML path. Its object implements [FrameSource](browser.py) and returns a complete 1920 × 1080 PNG for `frame(number, fps=60)`. Absolute time is `number / fps` seconds. A custom backend may run without Playwright. The default uses an offline Chrome page and CDP to read the canvas after awaiting `window.ready` and calling `window.setFrame(number, fps)` in headless mode.

The encoder compares reverse seeks with equivalent 120 Hz seeks and sequential playback. FFprobe checks stream properties and FFmpeg decodes the entire result for frame count, blank frames and fluorescent yellow-green pixels. Browser fonts and GPUs vary between machines. Review the final movie on the intended display.

## Optional audio analysis

No external scoring software runs by default. To analyze the finished movie, set `REELCUE_HOME` to a trusted local installation and pass `--reelcue`. Override its virtual environment with `REELCUE_PYTHON` if needed. The hook runs the installation's `scripts/video_analyzer.py` on the completed movie and writes `video.json`. A missing installation records `unavailable` and leaves the movie usable. A failing analyzer returns an error while preserving the completed export.
