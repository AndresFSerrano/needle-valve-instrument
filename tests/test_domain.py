import math
from dataclasses import replace

import pytest

from needle_valve_instrument.domain.calibration import fit_calibration, fit_pulses_per_ml
from needle_valve_instrument.domain.calibration_model import CalibrationModel, curve_volume
from needle_valve_instrument.domain.expression import ExpressionError, parse_formula
from needle_valve_instrument.domain.flow_control import ValveSearch, flow_tolerance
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
    flow_channels,
    has_encoder,
    has_valve,
    validate_settings,
)
from needle_valve_instrument.domain.units import TimeUnit, UnitSettings, VolumeUnit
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
from needle_valve_instrument.domain.wiring import Rail, WireRole, wiring_plan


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
    assert fit_pulses_per_ml([(60.0, 0)], 1.0) is None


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


def test_valve_search_halves_the_step_when_it_overshoots_and_grows_it_while_it_keeps_going():
    search = ValveSearch(10.0, 0.5, ValveSettings(positions=10))
    assert search.next_position(4.0, 2.0) == pytest.approx(4.5)
    assert search.next_position(12.0, 4.5) == pytest.approx(3.25)
    assert search.next_position(11.0, 3.25) == pytest.approx(1.75)


def test_valve_search_holds_inside_a_wider_band_and_stays_within_the_valve():
    search = ValveSearch(10.0, 0.5, ValveSettings(positions=10))
    assert search.next_position(9.6, 5.0) == 5.0
    assert search.next_position(9.2, 5.0) == 5.0
    assert search.next_position(8.0, 9.0) == 10


def test_flow_tolerance_is_five_percent_unless_the_sensor_resolution_is_coarser():
    measurement = MeasurementSettings(rate_window_ms=1000)
    assert flow_tolerance(10.0, ChannelCalibration(5.0), measurement) == pytest.approx(0.5)
    assert flow_tolerance(1.0, ChannelCalibration(5.0), measurement) == pytest.approx(0.2)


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


def test_wiring_starts_with_the_nineteen_cables_of_the_guide():
    settings = replace(InstrumentSettings(), encoder=EncoderSettings(kind=EncoderKind.NONE))
    wires = wiring_plan(settings).wires
    assert len(wires) == 19 + 8
    assert wires[0].start == Rail("bottom", "+", 3)
    assert {wire.role for wire in wires[:19]}.isdisjoint({WireRole.MOTOR, WireRole.ENCODER})


def test_single_channel_encoder_uses_one_signal_wire():
    wires = wiring_plan(InstrumentSettings()).wires
    signals = [wire for wire in wires if wire.role is WireRole.ENCODER]
    assert [(wire.start.label, wire.end.name) for wire in signals] == [("pin 4 del Arduino", "D0")]


def test_wiring_adds_motor_cables_for_each_driver():
    step_dir = replace(InstrumentSettings(), valve=ValveSettings(actuator=ActuatorKind.STEP_DIR))
    four_phase = replace(InstrumentSettings(), valve=ValveSettings(actuator=ActuatorKind.FOUR_PHASE))
    assert len(wiring_plan(step_dir).wires) == 19 + 9 + 3
    assert len(wiring_plan(four_phase).wires) == 19 + 8 + 3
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


def test_single_channel_encoder_ignores_pin_b():
    encoder = EncoderSettings(kind=EncoderKind.SINGLE_CHANNEL, pin_a=4, pin_b=8)
    assert validate_settings(replace(InstrumentSettings(), encoder=encoder)) == []
    quadrature = replace(encoder, kind=EncoderKind.QUADRATURE)
    assert SettingsIssue.ENCODER_PINS_REPEATED in validate_settings(replace(InstrumentSettings(), encoder=quadrature))


def test_run_closes_when_valve_starts_moving_and_keeps_its_position():
    session = MeasurementSession(MeasurementSettings(run_quiet_ms=2000, min_run_pulses=5))
    session.set_valve_position(9.0)
    for t_ms, pulses, position, moving in (
        (0, 0, 4.0, False),
        (100, 10, 4.0, False),
        (200, 20, 4.0, False),
        (300, 25, 4.2, True),
        (400, 30, 4.4, True),
        (500, 35, 5.0, False),
        (600, 45, 5.0, False),
        (700, 55, 5.0, False),
        (800, 60, 5.2, True),
    ):
        session.ingest(Sample(t_ms, 0, 0, 0, pulses, position, moving))
    assert [(run.valve_position, run.reference_pulses) for run in session.runs] == [(4.0, 20), (5.0, 20)]


def test_encoder_pins_cannot_collide():
    settings = replace(InstrumentSettings(), encoder=EncoderSettings(pin_a=8, pin_b=5))
    assert SettingsIssue.ENCODER_PINS_REPEATED in validate_settings(settings)
    no_encoder = replace(settings, encoder=EncoderSettings(kind=EncoderKind.NONE, pin_a=8))
    assert validate_settings(no_encoder) == []


def only_flow_sensor():
    return replace(
        InstrumentSettings(),
        pins=PinSettings(paddle_connected=False),
        valve=ValveSettings(actuator=ActuatorKind.NONE),
    )


def test_only_the_flow_sensor_wires_straight_to_the_arduino():
    plan = wiring_plan(only_flow_sensor())
    assert [(wire.start.label, wire.end.label) for wire in plan.wires] == [
        ("cable rojo del YF-S401", "5V del Arduino"),
        ("cable negro del YF-S401", "GND del Arduino"),
        ("cable amarillo del YF-S401", "pin 3 del Arduino"),
    ]
    assert not plan.breadboard
    assert not plan.paddle
    assert plan.components == ()
    assert plan.encoder is EncoderKind.NONE


def test_without_paddles_the_motor_still_uses_the_bottom_rails():
    plan = wiring_plan(replace(InstrumentSettings(), pins=PinSettings(paddle_connected=False)))
    assert len(plan.wires) == 2 + 3 + 8 + 3
    assert plan.breadboard
    assert plan.components == ()


def test_parts_that_are_not_connected_are_neither_validated_nor_measured():
    pins = PinSettings(paddle=3, beam_channel=0, threshold_channel=0, paddle_connected=False)
    settings = replace(only_flow_sensor(), pins=pins)
    assert validate_settings(settings) == []
    assert flow_channels(settings) == (FlowChannel.REFERENCE,)
    assert not has_valve(settings)
    assert not has_encoder(settings)
    assert flow_channels(InstrumentSettings()) == (FlowChannel.REFERENCE, FlowChannel.PADDLE)


def test_calibration_models_fit_lines_curves_and_free_formulas():
    pairs = [(20.0, 25), (40.0, 125), (60.0, 225), (20.0, 25)]
    linear = fit_calibration(pairs, CalibrationModel.LINEAR, 2.0)
    assert linear.coefficients == pytest.approx((-75.0, 5.0))
    assert linear.r_squared == pytest.approx(1.0)
    assert curve_volume(linear.model, linear.coefficients, 125) == pytest.approx(40.0)
    assert fit_calibration(pairs, CalibrationModel.CUBIC, 2.0) is None
    curved = [(volume, 2 * volume**2 + 3) for volume in (10.0, 20.0, 30.0, 40.0)]
    quadratic = fit_calibration(curved, CalibrationModel.QUADRATIC, 2.0)
    assert quadratic.coefficients == pytest.approx((3.0, 0.0, 2.0), abs=1e-6)
    exponential = [(volume, 4 * math.exp(0.05 * volume)) for volume in (10.0, 20.0, 40.0, 60.0)]
    custom = fit_calibration(exponential, CalibrationModel.CUSTOM, 2.0, "a*exp(b*V)")
    assert custom.coefficients == pytest.approx((4.0, 0.05), rel=1e-4)
    assert custom.r_squared == pytest.approx(1.0)
    proportional = fit_calibration(pairs, CalibrationModel.PROPORTIONAL, 2.0)
    assert proportional.coefficients == (proportional.pulses_per_ml,)


def test_formulas_only_accept_volume_parameters_and_math_functions():
    formula = parse_formula("k*(V - V0)^2 + 0,5")
    assert formula.parameters == ("k", "V0")
    assert formula.evaluate(3.0, (2.0, 1.0)) == pytest.approx(8.5)
    for text in ("", "a*b", "__import__('os')", "open(V)", "a*V; b", "V.real*a"):
        with pytest.raises(ExpressionError):
            parse_formula(text)


def test_units_convert_volume_and_flow_from_milliliters_and_seconds():
    imperial = UnitSettings(VolumeUnit.US_GALLON, TimeUnit.MINUTE)
    assert imperial.volume_from_ml(3785.411784) == pytest.approx(1.0)
    assert imperial.flow_from_ml_s(3785.411784 / 60) == pytest.approx(1.0)
    assert imperial.flow_to_ml_s(1.0) == pytest.approx(3785.411784 / 60)
    assert UnitSettings(VolumeUnit.LITER).coefficient_from_ml(5.0, 1) == pytest.approx(5000.0)
    assert UnitSettings(VolumeUnit.LITER, TimeUnit.HOUR).flow_from_ml_s(1.0) == pytest.approx(3.6)


def test_custom_formulas_keep_the_volume_unit_they_were_fitted_in():
    liters = [(volume, 4 * volume / 1000) for volume in (500.0, 1000.0, 2000.0)]
    fit = fit_calibration(liters, CalibrationModel.CUSTOM, 2.0, "k*V", 1 / 1000)
    assert fit.coefficients == pytest.approx((4.0,))
    assert fit.pulses_per_ml == pytest.approx(0.004)
