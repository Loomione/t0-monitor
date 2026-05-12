class EdgeTrigger:
    def __init__(self):
        self._state: dict[str, bool] = {}

    def should_fire(self, key: str, condition_met: bool) -> bool:
        prev = self._state.get(key, False)
        self._state[key] = condition_met
        return condition_met and not prev

    def reset(self, key: str):
        self._state.pop(key, None)
