import sys
import unittest
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services" / "traffic-generator" / "src"))

import environment
import schedule

MINUTES, TEST = 120, 96


def windows(calls):
    result = defaultdict(list)
    for call in calls:
        result[call.account, int(call.at // 60)].append(call)
    return result


class ScheduleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans = [schedule.build(f"essai-{number}", MINUTES, TEST) for number in range(20)]

    def test_same_seed_gives_the_same_plan(self):
        self.assertEqual(schedule.build("essai-0", MINUTES, TEST), self.plans[0])

    def test_all_scenarios_are_present(self):
        for calls in self.plans:
            self.assertEqual({call.scenario for call in calls}, {"L1", "L2", "L3", "L4", "L5", "A1", "A2", "A3", "A4"})

    def test_slow_attack_exists_only_in_the_test_part(self):
        for calls in self.plans:
            self.assertGreaterEqual(min(call.at for call in calls if call.scenario == "A4"), TEST * 60)

    def test_calibration_has_enough_windows(self):
        for calls in self.plans:
            labels = [any(call.malicious for call in group) for (_, minute), group in windows(calls).items() if 78 <= minute < 96]
            self.assertGreaterEqual(sum(labels), 19)
            self.assertGreaterEqual(len(labels) - sum(labels), 19)

    def test_one_window_never_mixes_two_attacks(self):
        for calls in self.plans:
            for group in windows(calls).values():
                self.assertLessEqual(len({call.scenario for call in group if call.malicious}), 1)

    def test_only_attack_scenarios_are_malicious(self):
        for call in self.plans[0]:
            self.assertEqual(call.malicious, call.scenario.startswith("A"))

    def test_addresses_and_agents_do_not_reveal_attacks(self):
        attacks = [call for call in self.plans[0] if call.malicious]
        normal = [call for call in self.plans[0] if not call.malicious]
        for field in ("address", "agent"):
            shared = {getattr(call, field) for call in normal}
            self.assertGreater(sum(getattr(call, field) in shared for call in attacks) / len(attacks), 0.8)

    def test_secrets_are_fake(self):
        for path, body in environment.objects():
            if path.endswith("/secrets"):
                self.assertEqual(body["stringData"], {"valeur": "faux"})


if __name__ == "__main__":
    unittest.main()
