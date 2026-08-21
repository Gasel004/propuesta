import unittest

from app.providers import fetch_nasa_power_current, fetch_openweather_current


class ProviderTest(unittest.TestCase):
    def test_nasa_power_is_normalized_to_observation_contract(self):
        payload = {
            "properties": {
                "parameter": {
                    "T2M": {"2026081619": 25.0},
                    "RH2M": {"2026081619": 60.0},
                    "WS10M": {"2026081619": 2.0},
                    "PS": {"2026081619": 900.0},
                    "PRECTOTCORR": {"2026081619": 0.4},
                    "ALLSKY_SFC_SW_DWN": {"2026081619": 400.0},
                }
            }
        }

        result = fetch_nasa_power_current(14.6, -90.5, lambda _url, _params: payload, "https://nasa.test")

        self.assertEqual(result["observed_at"], "2026-08-16T19:00:00+00:00")
        self.assertEqual(result["temperature_c"], 25.0)
        self.assertEqual(result["wind_kmh"], 7.2)
        self.assertEqual(result["uv_index"], 10.0)

    def test_openweather_is_normalized_from_metric_response(self):
        payload = {
            "dt": 1786906800,
            "main": {"temp": 23.5, "pressure": 850, "humidity": 70},
            "wind": {"speed": 3},
            "clouds": {"all": 40},
            "rain": {"3h": 3.0},
        }

        result = fetch_openweather_current(14.6, -90.5, "test-key", lambda _url, _params: payload, "https://weather.test")

        self.assertEqual(result["temperature_c"], 23.5)
        self.assertEqual(result["precipitation_mm"], 1.0)
        self.assertEqual(result["wind_kmh"], 10.8)
        self.assertEqual(result["cloud_pct"], 40.0)


if __name__ == "__main__":
    unittest.main()
