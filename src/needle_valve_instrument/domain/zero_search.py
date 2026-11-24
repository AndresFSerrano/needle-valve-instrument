from needle_valve_instrument.domain.sample import HomingState


class StartOpeningTracker:
    def __init__(self):
        self.start_position = None
        self.previous = None
        self.seat_position = None
        self.last_counts = None
        self.counted = False
        self.position = None

    def update(self, sample):
        if sample.valve_position is None:
            return self.position
        searching = sample.homing is HomingState.SEARCHING
        was_searching = self.previous is not None and self.previous.homing is HomingState.SEARCHING
        if searching and not was_searching:
            self.start_position = self.previous.valve_position if self.previous is not None else 0.0
            self.last_counts = sample.encoder_counts
            self.counted = False
            self.seat_position = sample.valve_position
        elif searching:
            self._follow(sample)
        elif was_searching and sample.homing is HomingState.FOUND and self.start_position is not None:
            self.position = max(0.0, abs(self.start_position - self.seat_position))
        self.previous = sample
        return self.position

    def _follow(self, sample):
        if sample.encoder_counts != self.last_counts:
            self.last_counts = sample.encoder_counts
            self.counted = True
            self.seat_position = sample.valve_position
        elif not self.counted:
            self.seat_position = sample.valve_position
