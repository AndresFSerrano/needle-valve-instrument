from dataclasses import replace

import pytest

from needle_valve_instrument.domain.calibration import fit_pulses_per_ml
from needle_valve_instrument.domain.flow_control import FlowControlParameters, next_valve_position
from needle_valve_instrument.domain.flow_rate import PulseRateEstimator
from needle_valve_instrument.domain.runs import FlowRun, RunDetector
from needle_valve_instrument.domain.sample import Sample
from needle_valve_instrument.domain.sensor_comparison import compare_sensors
from needle_valve_instrument.domain.session import MeasurementSession
from needle_valve_instrument.domain.settings import (
    ActuatorKind,
    CalibrationSettings,
    ChannelCalibration,
    EncoderKind,
    EncoderSettings,
    FlowChannel,
    InstrumentSettings,
    MeasurementSettings,
    MotorSettings,
    PinSettings,
    SettingsIssue,
    ValveSettings,
    validate_settings,
)
from needle_valve_instrument.domain.valve import (
    lost_turns,
    position_to_steps,
    steps_per_turn,
    steps_to_position,
    steps_to_turns,
    sweep_positions,
    turns_per_minute,
    valve_curve,
)
from needle_valve_instrument.domain.wiring import Rail, wiring_plan


def sample(t_ms, reference=0, paddle=0):
    return Sample(t_ms, 500, 400, paddle, reference)


def test_run_detector_closes_after_silence():
    detector = RunDetector(FlowChannel.REFERENCE, quiet_ms=1000, min_pulses=5)
    timeline = [sample(0), sample(100, 10, 4), sample(200, 20, 8), sample(800, 20, 8), sample(1300, 20, 8)]
    results = [detector.update(item) for item in timeline]
    run = results[-1]
    assert results[:-1] == [None, None, None, None]
    assert run.reference_pulses == 20
    assert run.paddle_pulses == 8
    assert run.duration_s == pytest.approx(0.2)


def test_run_detector_ignores_small_bumps():
    detector = RunDetector(FlowChannel.REFERENCE, quiet_ms=500, min_pulses=5)
    timeline = [sample(0), sample(100, 2), sample(700, 2)]
    assert [detector.update(item) for item in timeline] == [None, None, None]


def test_run_detector_survives_counter_reset():
    detector = RunDetector(FlowChannel.REFERENCE, quiet_ms=500, min_pulses=5)
    for item in (sample(0, 50), sample(100, 60), sample(200, 0), sample(300, 10), sample(900, 10)):
        run = detector.update(item)
    assert run.reference_pulses == 10


def test_rate_estimator_uses_window():
    estimator = PulseRateEstimator(window_ms=1000)
    rates = None
    for step in range(30):
        rates = estimator.update(sample(step * 100, step * 5))
    assert rates.reference_hz == pytest.approx(50)


def test_fit_recovers_slope_with_uncertainty():
    fit = fit_pulses_per_ml([(10, 55), (20, 111), (40, 219)], volume_resolution_ml=0.1)
    assert fit.pulses_per_ml == pytest.approx(5.5, abs=0.05)
    assert fit.uncertainty > 0
    assert fit.points == 3


def test_fit_without_volumes_returns_none():
    assert fit_pulses_per_ml([], 1.0) is None


def test_single_point_fit_keeps_reading_uncertainty():
    fit = fit_pulses_per_ml([(60, 330)], volume_resolution_ml=2.0)
    assert fit.pulses_per_ml == pytest.approx(5.5)
    assert fit.uncertainty > 0


def test_position_steps_round_trip_for_two_and_a_half_turns():
    valve = ValveSettings(turns=2.5, positions=10, motor=MotorSettings(steps_per_revolution=200, microsteps=2))
    assert position_to_steps(10, valve) == 1000
    assert steps_to_position(500, valve) == pytest.approx(5)


def test_inverted_motor_negates_steps():
    valve = ValveSettings(motor=MotorSettings(inverted=True))
    assert position_to_steps(1, valve) < 0
    assert steps_to_position(position_to_steps(1, valve), valve) == pytest.approx(1)


def test_controller_respects_deadband_and_limits():
    valve = ValveSettings(positions=10)
    parameters = FlowControlParameters(10.0, 0.5, 1.0)
    assert next_valve_position(parameters, 9.5, 4.0, valve) == 4.0
    assert next_valve_position(parameters, 6.0, 4.0, valve) == pytest.approx(6.0)
    assert next_valve_position(parameters, 0.0, 9.0, valve) == 10


def test_session_tags_runs_with_valve_position_and_volume():
    session = MeasurementSession(MeasurementSettings(run_quiet_ms=300, min_run_pulses=5))
    session.set_valve_position(3.0)
    for item in (sample(0), sample(100, 10), sample(200, 20), sample(600, 20)):
        session.ingest(item)
    session.assign_volume(1, 4.0)
    assert session.runs[0].valve_position == 3.0
    assert session.runs[0].volume_ml == 4.0


def test_valve_curve_groups_by_position():
    session = MeasurementSession(MeasurementSettings(run_quiet_ms=300, min_run_pulses=5))
    for position, pulses in ((2.0, 20), (2.0, 40), (5.0, 80)):
        session.set_valve_position(position)
        session.restart_counting()
        for item in (sample(0), sample(1000, pulses), sample(1500, pulses)):
            session.ingest(item)
    curve = valve_curve(session.runs, FlowChannel.REFERENCE, ValveSettings())
    assert [point.position for point in curve] == [2.0, 5.0]
    assert curve[0].runs == 2
    assert curve[0].mean_rate_hz == pytest.approx(30)
    assert curve[0].deviation_hz > 0


def run(number, reference, paddle, volume=None):
    return FlowRun(number, 0, 10.0, paddle, reference, volume_ml=volume)


def test_comparison_without_calibration_uses_pulse_rates():
    comparison = compare_sensors([run(1, 100, 50), run(2, 200, 100)], CalibrationSettings())
    assert comparison.in_flow_units is False
    assert comparison.slope == pytest.approx(0.5)
    assert comparison.correlation == pytest.approx(1.0)
    assert comparison.mean_difference_percent is None


def test_comparison_with_calibration_gives_flows_and_errors_against_cylinder():
    calibration = CalibrationSettings(paddle=ChannelCalibration(2.0), reference=ChannelCalibration(5.0))
    comparison = compare_sensors([run(1, 100, 44, volume=20.0), run(2, 200, 80, volume=40.0)], calibration)
    first, second = comparison.points
    assert comparison.in_flow_units is True
    assert first.reference == pytest.approx(2.0)
    assert first.paddle == pytest.approx(2.2)
    assert first.difference_percent == pytest.approx(10.0)
    assert first.reference_error_percent == pytest.approx(0.0)
    assert first.paddle_error_percent == pytest.approx(10.0)
    assert second.difference_percent == pytest.approx(0.0)
    assert comparison.mean_difference_percent == pytest.approx(5.0)
    assert comparison.deviation_percent > 0


def test_comparison_of_no_runs_is_empty():
    comparison = compare_sensors([], CalibrationSettings())
    assert comparison.points == ()
    assert comparison.slope is None
    assert comparison.correlation is None


def test_turns_and_speed_follow_motor_settings():
    valve = ValveSettings(motor=MotorSettings(steps_per_revolution=200, microsteps=4, step_interval_us=1000))
    assert steps_per_turn(valve) == 800
    assert steps_to_turns(400, valve) == pytest.approx(0.5)
    assert turns_per_minute(valve) == pytest.approx(75)


def test_default_settings_are_valid():
    assert validate_settings(InstrumentSettings()) == []


def test_pulse_pin_must_support_interrupts():
    settings = replace(InstrumentSettings(), pins=PinSettings(paddle=7))
    assert SettingsIssue.PADDLE_PIN_WITHOUT_INTERRUPT in validate_settings(settings)


def test_motor_pins_cannot_collide_with_sensors():
    motor = MotorSettings(pins=(2, 9, 10, 11))
    settings = replace(InstrumentSettings(), valve=ValveSettings(actuator=ActuatorKind.STEP_DIR, motor=motor))
    assert SettingsIssue.MOTOR_PINS_REPEATED in validate_settings(settings)


def test_wiring_follows_configured_pins():
    pins = PinSettings(paddle=3, reference=2, beam_channel=4, threshold_channel=5)
    settings = replace(InstrumentSettings(), pins=pins)
    labels = {wire.end.label for wire in wiring_plan(settings).wires}
    assert {"pin 3 del Arduino", "pin 2 del Arduino", "A4 del Arduino", "A5 del Arduino"} <= labels


def test_wiring_has_the_nineteen_cables_of_the_guide_without_motor():
    manual = replace(
        InstrumentSettings(),
        valve=ValveSettings(actuator=ActuatorKind.MANUAL),
        encoder=EncoderSettings(kind=EncoderKind.NONE),
    )
    wires = wiring_plan(manual).wires
    assert len(wires) == 19
    assert wires[0].start == Rail("bottom", "+", 3)


def test_wiring_adds_motor_cables_for_each_driver():
    step_dir = replace(InstrumentSettings(), valve=ValveSettings(actuator=ActuatorKind.STEP_DIR))
    four_phase = replace(InstrumentSettings(), valve=ValveSettings(actuator=ActuatorKind.FOUR_PHASE))
    assert len(wiring_plan(step_dir).wires) == 32
    assert len(wiring_plan(four_phase).wires) == 31
    assert wiring_plan(step_dir).actuator is ActuatorKind.STEP_DIR


def test_default_motor_is_the_one_cristian_uses():
    valve = ValveSettings()
    assert valve.actuator is ActuatorKind.FOUR_PHASE
    assert steps_per_turn(valve) == 2048
    assert valve.motor.pins == (8, 9, 10, 11)
    assert turns_per_minute(valve) == pytest.approx(12, abs=0.01)
    assert position_to_steps(1, valve) == 512
    assert sweep_positions(valve) == (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 0)


def test_lost_turns_compares_motor_with_encoder():
    settings = replace(InstrumentSettings(), encoder=EncoderSettings(counts_per_turn=80))
    moved = Sample(0, 0, 0, 0, 0, motor_steps=2048, encoder_counts=60)
    assert lost_turns(moved, settings) == pytest.approx(0.25)
    assert lost_turns(sample(0), settings) is None


def test_encoder_pins_cannot_collide():
    settings = replace(InstrumentSettings(), encoder=EncoderSettings(pin_a=8, pin_b=5))
    assert SettingsIssue.ENCODER_PINS_REPEATED in validate_settings(settings)
    no_encoder = replace(settings, encoder=EncoderSettings(kind=EncoderKind.NONE, pin_a=8))
    assert validate_settings(no_encoder) == []
