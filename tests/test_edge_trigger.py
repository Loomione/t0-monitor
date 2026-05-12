#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from utils.edge_trigger import EdgeTrigger


class TestEdgeTrigger:
    def setup_method(self):
        self.et = EdgeTrigger()

    def test_no_fire_on_false(self):
        assert self.et.should_fire("a", False) is False

    def test_fire_on_transition(self):
        assert self.et.should_fire("a", True) is True

    def test_no_fire_on_consecutive_true(self):
        self.et.should_fire("a", True)
        assert self.et.should_fire("a", True) is False

    def test_re_fire_after_reset(self):
        self.et.should_fire("a", True)
        self.et.should_fire("a", False)  # condition clears
        assert self.et.should_fire("a", True) is True  # re-trigger

    def test_reset_clears_state(self):
        self.et.should_fire("b", True)
        self.et.reset("b")
        assert self.et.should_fire("b", True) is True

    def test_independent_keys(self):
        assert self.et.should_fire("x", False) is False
        assert self.et.should_fire("y", True) is True
        assert self.et.should_fire("x", True) is True  # independent
