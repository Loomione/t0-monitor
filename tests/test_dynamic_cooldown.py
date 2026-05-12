#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from utils.cooldown import DynamicCooldown


class TestDynamicCooldown:
    def setup_method(self):
        self.dc = DynamicCooldown()

    def test_high_score_shorter_cooldown(self):
        c_high = self.dc.get_cooldown("add_zone", 85, 0)
        c_low = self.dc.get_cooldown("add_zone", 30, 0)
        assert c_high < c_low, f"high={c_high} >= low={c_low}"

    def test_frequent_penalty(self):
        c0 = self.dc.get_cooldown("t_long_dip", 70, 0)
        c3 = self.dc.get_cooldown("t_long_dip", 70, 3)
        assert c3 > c0, f"same_day=3 ({c3}) should be > 0 ({c0})"

    def test_default_cooldown(self):
        c = self.dc.get_cooldown("unknown_signal", 50, 0)
        assert c >= 120  # should have a reasonable default

    def test_stop_loss_cooldown(self):
        c = self.dc.get_cooldown("stop_loss", 95, 0)
        assert c >= 120, f"stop_loss cooldown too short: {c}s"

    def test_base_cooldown_lookup(self):
        # add_zone should have 600s base cooldown
        c = self.dc.get_cooldown("add_zone", 50, 0)
        assert c >= 300, f"add_zone base cooldown too short: {c}s"
