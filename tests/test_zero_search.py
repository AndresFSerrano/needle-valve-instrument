from needle_valve_instrument.domain.sample import HomingState, Sample
from needle_valve_instrument.domain.zero_search import StartOpeningTracker


def sample(position, counts, homing):
    return Sample(0, 0, 0, 0, 0, valve_position=position, encoder_counts=counts, homing=homing)


def feed(tracker, samples):
    for item in samples:
        tracker.update(item)
    return tracker.position


def test_start_opening_is_travel_until_the_last_encoder_count():
    samples = [
        sample(0.0, 0, HomingState.IDLE),
        sample(-0.1, 0, HomingState.SEARCHING),
        sample(-0.5, -1, HomingState.SEARCHING),
        sample(-1.6, -2, HomingState.SEARCHING),
        sample(-1.9, -2, HomingState.SEARCHING),
        sample(0.0, 0, HomingState.FOUND),
    ]
    assert feed(StartOpeningTracker(), samples) == 1.6


def test_start_opening_with_switch_uses_the_last_searching_position():
    samples = [
        sample(0.0, 0, HomingState.IDLE),
        sample(-0.4, 0, HomingState.SEARCHING),
        sample(-0.8, 0, HomingState.SEARCHING),
        sample(0.0, 0, HomingState.FOUND),
    ]
    assert feed(StartOpeningTracker(), samples) == 0.8


def test_failed_search_leaves_start_opening_unknown():
    samples = [
        sample(0.0, 0, HomingState.IDLE),
        sample(-1.0, 0, HomingState.SEARCHING),
        sample(-1.0, 0, HomingState.FAILED),
    ]
    assert feed(StartOpeningTracker(), samples) is None
