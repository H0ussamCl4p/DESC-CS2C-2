import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "services" / "traffic-generator"))
import generate  # noqa: E402

HOURS = (2, 6)


def windows(calls, malicious, first, last):
    return {(run.account, int(moment // 60)) for moment, run, _ in calls
            if run.scenario.startswith("A") == malicious and first <= moment < last}


class GenerateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans = [(hours * 3600, generate.plan(hours * 3600, seed)) for hours in HOURS for seed in range(20)]

    def test_all_scenarios(self):
        for seconds, calls in self.plans:
            self.assertEqual({run.scenario for _, run, _ in calls},
                             {"L1", "L2", "L3", "L4", "L5", "A1", "A2", "A3", "A4"})

    def test_a4_only_in_test(self):
        for seconds, calls in self.plans:
            self.assertGreaterEqual(min(m for m, run, _ in calls if run.scenario == "A4"), seconds * 0.8)

    def test_enough_windows_to_calibrate(self):
        for seconds, calls in self.plans:
            attacks = windows(calls, True, seconds * 0.65, seconds * 0.8)
            self.assertGreaterEqual(len(attacks), 19)
            self.assertGreaterEqual(len(windows(calls, False, seconds * 0.65, seconds * 0.8) - attacks), 19)

    def test_one_attack_type_per_window(self):
        for seconds, calls in self.plans:
            seen = {}
            for moment, run, _ in calls:
                if run.scenario.startswith("A"):
                    key = (run.account, int(moment // 60))
                    self.assertEqual(seen.setdefault(key, run.scenario), run.scenario)

    def test_attacks_and_normal_traffic_use_the_same_tools(self):
        for seconds, calls in self.plans:
            for malicious in (True, False):
                agents = {run.agent for _, run, _ in calls if run.scenario.startswith("A") == malicious}
                self.assertLessEqual(set(generate.TOOL_AGENTS), agents)

    def test_same_seed_same_plan(self):
        self.assertEqual(generate.plan(7200, 1), generate.plan(7200, 1))


if __name__ == "__main__":
    unittest.main()
