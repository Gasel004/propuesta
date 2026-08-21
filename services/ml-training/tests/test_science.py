import unittest

import numpy as np
import pandas as pd

from science import make_sequences, regularize_hourly, stl_filter


class TemporalPreprocessingTest(unittest.TestCase):
    def test_regularize_hourly_sorts_deduplicates_and_interpolates(self):
        frame = pd.DataFrame({
            "timestamp": [
                "2026-01-01T02:00:00Z",
                "2026-01-01T00:00:00Z",
                "2026-01-01T01:00:00Z",
                "2026-01-01T01:00:00Z",
            ],
            "temperature_c": [24.0, 20.0, 22.0, 24.0],
        })

        result = regularize_hourly(frame, ["temperature_c"])

        self.assertEqual(len(result), 3)
        self.assertEqual(list(result.index.hour), [0, 1, 2])
        self.assertEqual(float(result.iloc[1, 0]), 23.0)

    def test_stl_replaces_an_extreme_spike(self):
        periods = np.arange(96)
        frame = pd.DataFrame({"temperature_c": 20 + np.sin(periods * 2 * np.pi / 24)})
        frame.loc[48, "temperature_c"] = 100

        filtered, anomalies = stl_filter(frame, ["temperature_c"])

        self.assertGreaterEqual(anomalies["temperature_c"], 1)
        self.assertLess(float(filtered.loc[48, "temperature_c"]), 50.0)

    def test_make_sequences_returns_multi_horizon_shapes(self):
        values = np.arange(20, dtype=float).reshape(10, 2)

        x, y = make_sequences(values, lookback=3, horizons=[1, 2])

        self.assertEqual(x.shape, (6, 3, 2))
        self.assertEqual(y.shape, (6, 2, 2))
        np.testing.assert_array_equal(y[0, 0], values[3])
        np.testing.assert_array_equal(y[0, 1], values[4])


if __name__ == "__main__":
    unittest.main()
