#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from engine.merging.signal_gate import SignalGate


class TestSignalGate:
    def setup_method(self):
        self.gate = SignalGate({"gate": {}})

    def _make_sig(self, stock="603929"):
        return {"stock": stock, "signal": "test_signal"}

    def test_first_pass(self):
        assert self.gate.can_pass(self._make_sig()) is True

    def test_interval_block(self):
        self.gate.can_pass(self._make_sig("603929"))
        assert self.gate.can_pass(self._make_sig("603929")) is False

    def test_different_stocks_no_block(self):
        self.gate.can_pass(self._make_sig("603929"))
        assert self.gate.can_pass(self._make_sig("002475")) is True

    def test_reset_daily(self):
        for _ in range(5):
            self.gate.can_pass(self._make_sig("test"))
        self.gate.reset_daily()
        assert self.gate.can_pass(self._make_sig("test")) is True
