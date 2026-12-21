"""The sample arrangement and music gates run entirely in memory."""

import unittest

import numpy as np

from music import PER_FRAME, synth, validate


class MusicTests(unittest.TestCase):
    def test_full_arrangements(self):
        for frames in (1980, 1080):
            with self.subTest(frames=frames):
                audio = synth(frames)
                report = validate(audio, frames)
                self.assertEqual(report["samples"], frames * 800)
                self.assertLess(report["peak"], 0.7)
                self.assertGreater(min(report["rms"]), 0.01)
                self.assertLess(np.abs(audio[-100:]).max(), 0.001)
                np.testing.assert_array_equal(audio, synth(frames))

    def test_length_and_channel_count(self):
        sample = np.full((PER_FRAME, 2), 0.12, dtype=np.float32)
        for invalid in (
            sample[:-1],
            sample[:, 0],
            sample[:, :1],
            np.vstack([sample, sample]),
        ):
            with self.assertRaises(ValueError):
                validate(invalid, 1)

    def test_nonfinite_clipping_and_silence(self):
        for invalid in (float("nan"), float("inf"), 1.001, -1.001, 0):
            samples = np.full((PER_FRAME, 2), 0.12)
            samples[:, 0] = invalid
            with self.assertRaises(ValueError):
                validate(samples, 1)
        with self.assertRaises(ValueError):
            validate(np.zeros((PER_FRAME, 2)), 1)


if __name__ == "__main__":
    unittest.main()
