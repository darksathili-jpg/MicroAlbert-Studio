import unittest

import numpy as np

from pilot_speech import make_utterance, viseme
from pilot_sync import FEATURE_SIZE, VIDEO_HALO, match_audio, match_video, pack_features, unpack_features


class SpeechTest(unittest.TestCase):
    def test_bilabial_closure_and_rounded_french_vowels(self):
        for symbol in ("b", "p", "m"):
            self.assertEqual(viseme(symbol)[1], (0.0, 0.0, 0.0))
        jaw, rounding, stretch = viseme("ˈɔ̃")[1]
        self.assertGreater(jaw, 0)
        self.assertGreater(rounding, stretch)
        self.assertGreater(viseme("ˌi")[1][2], viseme("ˌi")[1][1])

    def test_centers_follow_samples_and_duplicate_clause_pause_is_replaced(self):
        wave = bytes(400)
        speech, cues = make_utterance(10_000, "une syllabe", wave,
                                       [(10, ""), (10, "b"), (95, "u"), (180, "")], 1000)
        self.assertEqual(speech["endMs"], 10_200)
        self.assertEqual([x["ipa"] for x in speech["phonemes"]], ["b", "u", ""])
        self.assertEqual(speech["phonemes"][1]["centerMs"], 10_137.5)
        self.assertEqual(cues[2]["ms"], 10_137.5)
        self.assertEqual(cues[2]["mouthRound"], .90)


class SyncTest(unittest.TestCase):
    def test_audio_timestamp_and_sample_delay(self):
        rate = 22050
        expected = np.random.default_rng(19).standard_normal(rate * 3)
        self.assertEqual(match_audio(expected, expected, rate, 1200, 0)[0], 1200)
        delay = rate // 5
        actual = np.pad(expected, (delay, 0))[:-delay]
        timestamp, similarity = match_audio(expected, actual, rate, 1200, 0)
        self.assertEqual(timestamp, 1400)
        self.assertAlmostEqual(similarity, 1.0)
        timestamp, _ = match_audio(expected, expected, rate, 1200, 200)
        self.assertEqual(timestamp, 1400)

    def test_image_series_matches_shifted_visible_motion(self):
        width, height = FEATURE_SIZE
        actual = np.random.default_rng(42).integers(0, 256, (80, height, width), dtype=np.uint8)
        reference = actual[30 - VIDEO_HALO:30 + VIDEO_HALO + 1]
        packed = pack_features(reference)
        np.testing.assert_array_equal(unpack_features(packed), reference)
        milliseconds = np.arange(len(actual)) * (1000 / 30)
        shifted = np.concatenate((actual[:6], actual[:-6]))
        timestamp, error, margin = match_video(reference, shifted, milliseconds, 1000)
        self.assertAlmostEqual(timestamp, 1200, places=6)
        self.assertEqual(error, 0)
        self.assertGreater(margin, 5)


if __name__ == "__main__":
    unittest.main()
