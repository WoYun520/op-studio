// The interactive controller and offline mixer share this absolute 60 Hz clock.
export const cuts = [
  'crystal-prism-wipe',
  'porcelain-louvre',
  'aluminum-aperture',
  'monograph-slide',
  'daylight-focus',
];
const views = ['pavilion', 'index', 'louvres', 'ruler', 'type', 'close'];
const voices = ['paper', 'caliper', 'glass', 'overtone'];

export class BeatDeck {
  constructor({ title, scenes }) {
    if (typeof title !== 'string' || !title.trim() || !Array.isArray(scenes) || !scenes.length)
      throw Error('Missing title or scenes');
    this.title = title;
    this.total = 0;
    this.stops = [];
    this.scenes = scenes.map((scene, i) => {
      const { frames, beats, transition, view } = scene;
      const cut = i === 0 ? 0 : (scene.cutFrames ?? 54);
      const start = this.total;
      const invalid = (detail) => {
        throw Error(`Scene ${i + 1}: ${detail}`);
      };
      if (
        !views.includes(view) ||
        ![scene.title, scene.caption, scene.notes].every((s) => typeof s === 'string' && s.trim())
      )
        invalid('supply a view, title, caption and speaker notes');
      if (
        !Number.isSafeInteger(frames) ||
        !Number.isSafeInteger(cut) ||
        cut < 0 ||
        cut >= frames ||
        (i && (!cuts.includes(transition) || !cut))
      )
        invalid('invalid duration or transition');
      if (!Array.isArray(beats) || beats[0]?.at !== 0) invalid('first beat must start at frame 0');
      const first = this.stops.length;
      beats.forEach(({ at, sound }, j) => {
        if (
          !Number.isSafeInteger(at) ||
          at >= frames ||
          (j && (at <= beats[j - 1].at || at < cut)) ||
          !voices.includes(sound)
        )
          invalid('check beat order, cut length and sound');
        this.stops.push({ frame: start + at, sample: (start + at) * 800, scene: i, beat: j, sound });
      });
      this.total += frames;
      return { ...scene, cut, first, start, peak: this.total - 1 };
    });
  }

  position(k, fps = 60) {
    if (!Number.isFinite(k) || !Number.isFinite(fps) || fps <= 0)
      throw new RangeError('Invalid frame or rate');
    const frame = Math.max(0, Math.min((k * 60) / fps, this.total - 1));
    const index = this.stops.findLastIndex((stop) => stop.frame <= frame);
    const stop = this.stops[index];
    const scene = this.scenes[stop.scene];
    const end = (this.stops[index + 1]?.frame ?? this.total) - 1;
    const phase = end === stop.frame ? 1 : Math.min(1, (frame - stop.frame) / (end - stop.frame));
    return {
      frame,
      index,
      scene: stop.scene,
      beat: stop.beat,
      local: frame - scene.start,
      end,
      progress: Math.min(1, (stop.beat + phase) / scene.beats.length),
    };
  }
}
