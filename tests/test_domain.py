import math
from dataclasses import replace

import pytest

from needle_valve_instrument.domain.calibration import fit_calibration, fit_pulses_per_ml
from needle_valve_instrument.domain.calibration_model import CalibrationModel, curve_volume
from needle_valve_instrument.domain.expression import ExpressionError, parse_formula
from needle_valve_instrument.domain.flow_control import ValveSearch, flow_tolerance
from needle_valve_instrument.domain.flow_rate import PulseRateEstimator
from needle_valve_instrument.domain.pid import PidController, PidGains
from needle_valve_instrument.domain.runs import FlowRun, RunDetector
from needle_valve_instrument.domain.sample import Sample
from needle_valve_instrument.domain.sensor_comparison import compare_sensors
from needle_valve_instrument.domain.session import MeasurementSession
from needle_valve_instrument.domain.settings import (
    ActuatorKind,
    BlowerSettings,
    CalibrationSettings,
    ChannelCalibration,
    ChartSettings,
    ControlSettings,
    EncoderKind,
    EncoderSettings,
    FlowChannel,
    FrontPanelSettings,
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
from needle_valve_instrument.domain.step_tuning import (
    FirstOrderModel,
    StepTuning,
    TuningPhase,
    fit_first_order,
    simc_gains,
    step_target,
)
from needle_valve_instrument.domain.units import TimeUnit, UnitSettings, VolumeUnit
from needle_valve_instrument.domain.valve import (
    lost_turns,
    opening_percent,
    position_from_opening,
    position_to_steps,
    steps_per_turn,
    steps_to_position,
    steps_to_turns,
    sweep_positions,
    turns_per_minute,
    valve_curve,
)
from needle_valve_instrument.domain.wiring import ComponentKind, Hole, Rail, WireRole, wiring_plan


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


def test_rate_estimator_times_pulses_instead_of_counting_them():
    estimator = PulseRateEstimator(window_ms=1000)
    period_ms = 59
    readings = []
    for t_ms in range(0, 5000, 10):
        rates = estimator.update(sample(t_ms, t_ms // period_ms))
        if t_ms >= 1500:
            readings.append(rates.reference_hz)
    assert max(readings) == pytest.approx(1000 / period_ms, rel=0.02)
    assert min(readings) == pytest.approx(1000 / period_ms, rel=0.02)


def test_rate_estimator_falls_to_zero_when_pulses_stop():
    estimator = PulseRateEstimator(window_ms=1000)
    for t_ms in range(0, 2000, 10):
        estimator.update(sample(t_ms, t_ms // 50))
    assert estimator.update(sample(2000, 40)).reference_hz == pytest.approx(20)
    assert estimator.update(sample(2200, 40)).reference_hz == pytest.approx(10)
    assert estimator.update(sample(2500, 40)).reference_hz < 5
    assert estimator.update(sample(4100, 40)).reference_hz == 0


def test_rate_estimator_ignores_pulses_counted_before_it_started():
    estimator = PulseRateEstimator(window_ms=1000)
    assert estimator.update(sample(0, 5000)).reference_hz == 0
    assert estimator.update(sample(50, 5001)).reference_hz == 0
    assert estimator.update(sample(100, 5002)).reference_hz == pytest.approx(20)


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


class FirstOrderPlant:
    def __init__(self, gain, time_constant_s, dead_time_s, opening, dt_s=0.1):
        self.gain = gain
        self.time_constant_s = time_constant_s
        self.dt_s = dt_s
        self.inputs = [opening] * round(dead_time_s / dt_s)
        self.flow = gain * opening

    def advance(self, opening):
        self.inputs.append(opening)
        delayed = self.inputs.pop(0) if len(self.inputs) > 1 else opening
        self.flow += (self.gain * delayed - self.flow) * self.dt_s / self.time_constant_s
        return self.flow


def run_loop(gains, setpoint, seconds, period_s=1.0, disturbance=0.0):
    plant = FirstOrderPlant(0.3, 2.0, 0.0, 20.0)
    pid = PidController(gains, period_s, 20.0)
    output = 20.0
    ticks_per_period = round(period_s / plant.dt_s)
    for tick in range(round(seconds / plant.dt_s)):
        if tick % ticks_per_period == 0:
            output = pid.update(setpoint, plant.flow - disturbance)
        plant.advance(output)
    return plant.flow - disturbance


def test_pid_opens_the_valve_when_flow_is_low_and_closes_it_when_high():
    assert PidController(PidGains(2.0), 1.0, 50.0).update(10.0, 8.0) == pytest.approx(54.0)
    assert PidController(PidGains(2.0), 1.0, 50.0).update(10.0, 12.0) == pytest.approx(46.0)


def test_pid_integral_removes_the_offset_that_proportional_leaves():
    proportional = run_loop(PidGains(2.0), 9.0, 120, disturbance=2.0)
    integral = run_loop(PidGains(2.0, 4.0), 9.0, 120, disturbance=2.0)
    assert abs(9.0 - proportional) > 0.5
    assert integral == pytest.approx(9.0, abs=0.05)


def test_pid_output_is_clamped_and_does_not_wind_up():
    pid = PidController(PidGains(5.0, 1.0), 1.0, 90.0)
    for _ in range(20):
        assert pid.update(100.0, 0.0) == 100.0
    assert pid.update(10.0, 12.0) < 100.0


def test_pid_starts_from_the_current_opening_and_differentiates_the_measurement():
    pid = PidController(PidGains(1.0, None, 2.0), 1.0, 35.0)
    assert pid.update(10.0, 10.0) == pytest.approx(35.0)
    assert pid.update(20.0, 10.0) == pytest.approx(45.0)
    assert pid.update(20.0, 12.0) == pytest.approx(35.0 + 8.0 - 4.0)


def test_pid_skips_a_period_without_a_fresh_reading():
    pid = PidController(PidGains(1.0, 2.0), 1.0, 50.0)
    assert pid.update(10.0, 8.0, 100) is not None
    assert pid.update(10.0, 8.0, 100) is None


def step_response(gain, time_constant_s, dead_time_s, change, baseline=2.0):
    points = []
    for index in range(400):
        t = index * 0.1
        rise = 0.0 if t < dead_time_s else 1 - math.exp(-(t - dead_time_s) / time_constant_s)
        points.append((t, baseline + gain * change * rise))
    return points


def test_two_point_fit_recovers_the_first_order_model():
    points = step_response(0.3, 2.5, 0.8, 20.0)
    model = fit_first_order(points, 2.0, 8.0, 20.0)
    assert model.gain == pytest.approx(0.3)
    assert model.time_constant_s == pytest.approx(2.5, rel=0.05)
    assert model.dead_time_s == pytest.approx(0.8, abs=0.1)


def test_two_point_fit_handles_a_downward_step():
    points = step_response(0.3, 2.5, 0.8, -20.0, baseline=8.0)
    model = fit_first_order(points, 8.0, 2.0, -20.0)
    assert model.gain == pytest.approx(0.3)
    assert model.time_constant_s == pytest.approx(2.5, rel=0.05)


def test_simc_pi_rules():
    gains = simc_gains(FirstOrderModel(0.5, 4.0, 1.5))
    assert gains.kp == pytest.approx(4.0 / (0.5 * 3.0))
    assert gains.ti_s == pytest.approx(4.0)
    assert gains.td_s == 0.0
    slow = simc_gains(FirstOrderModel(0.5, 40.0, 1.5))
    assert slow.ti_s == pytest.approx(12.0)
    fast = simc_gains(FirstOrderModel(0.5, 4.0, 0.0), tau_c_floor_s=1.0)
    assert fast.kp == pytest.approx(8.0)
    sampled = simc_gains(FirstOrderModel(0.5, 4.0, 1.5), period_s=2.0)
    assert sampled.kp == pytest.approx(4.0 / (0.5 * 5.0))
    assert simc_gains(FirstOrderModel(-0.5, 4.0, 1.0)) is None


def test_step_goes_down_when_it_would_pass_full_opening():
    assert step_target(30.0, 20.0) == 50.0
    assert step_target(90.0, 20.0) == 70.0


def drive_tuning(tuning, plant, seconds):
    for tick in range(round(seconds / plant.dt_s)):
        flow = plant.advance(tuning.opening)
        if tuning.update(tick * plant.dt_s, flow, False) in (TuningPhase.DONE, TuningPhase.FAILED):
            break
    return tuning


def test_step_tuning_holds_steps_and_fits_simc_gains():
    plant = FirstOrderPlant(0.3, 2.5, 0.8, 40.0)
    tuning = StepTuning(40.0, 20.0, 0.05)
    assert tuning.opening == 40.0
    drive_tuning(tuning, plant, 120)
    assert tuning.phase is TuningPhase.DONE
    assert tuning.opening == 60.0
    assert tuning.model.gain == pytest.approx(0.3, rel=0.05)
    assert tuning.model.time_constant_s == pytest.approx(2.5, rel=0.1)
    assert tuning.model.dead_time_s == pytest.approx(0.8, abs=0.2)
    assert tuning.gains == simc_gains(tuning.model)


def test_step_tuning_opens_a_closed_valve_first_and_fails_without_response():
    tuning = StepTuning(5.0, 20.0, 0.05)
    assert tuning.opening == 30.0
    drive_tuning(tuning, FirstOrderPlant(0.0, 2.0, 0.0, 30.0), 120)
    assert tuning.phase is TuningPhase.FAILED


def test_control_settings_are_validated():
    assert validate_settings(replace(InstrumentSettings(), control=ControlSettings(period_s=0))) == [
        SettingsIssue.INVALID_CONTROL_PERIOD
    ]
    assert validate_settings(replace(InstrumentSettings(), control=ControlSettings(kp=-1))) == [
        SettingsIssue.NEGATIVE_CONTROL_GAINS
    ]
    assert validate_settings(replace(InstrumentSettings(), control=ControlSettings(tuning_step_percent=0))) == [
        SettingsIssue.INVALID_TUNING_STEP
    ]


def test_opening_and_position_convert_both_ways():
    valve = ValveSettings(turns=2.6, positions=10)
    assert opening_percent(4.0, valve) == pytest.approx(40)
    assert position_from_opening(55.0, valve) == pytest.approx(5.5)


def _front(**changes):
    settings = InstrumentSettings()
    pins = replace(settings.pins, hall=5, hall_connected=True)
    blower = BlowerSettings(connected=True, pwm_pin=6, knob_channel=2)
    panel = FrontPanelSettings(display_connected=True, valve_knob_connected=True, valve_knob_channel=3)
    return replace(settings, pins=pins, blower=blower, front_panel=panel, **changes)


def test_planned_front_panel_pins_are_valid_on_the_uno():
    assert validate_settings(_front()) == []


def test_hall_on_the_encoder_pin_is_rejected():
    settings = _front()
    settings = replace(settings, pins=replace(settings.pins, hall=4))
    assert SettingsIssue.HALL_PIN_REPEATED in validate_settings(settings)


def test_blower_needs_a_pwm_pin():
    settings = replace(_front(), blower=BlowerSettings(connected=True, pwm_pin=7, knob_channel=2))
    issues = validate_settings(settings)
    assert SettingsIssue.BLOWER_PIN_WITHOUT_PWM in issues


def test_knob_on_sda_collides_with_the_display():
    settings = replace(_front(), blower=BlowerSettings(connected=True, pwm_pin=6, knob_channel=4))
    assert SettingsIssue.DISPLAY_PINS_TAKEN in validate_settings(settings)


def test_default_valve_knob_on_a5_is_valid_without_the_display():
    settings = replace(InstrumentSettings(), front_panel=FrontPanelSettings(valve_knob_connected=True))
    assert validate_settings(settings) == []


def test_valve_knob_on_a5_takes_the_display_pins_on_the_uno():
    panel = FrontPanelSettings(display_connected=True, valve_knob_connected=True, valve_knob_channel=5)
    assert validate_settings(replace(_front(), front_panel=panel)) == [SettingsIssue.DISPLAY_PINS_TAKEN]


def test_valve_knob_cannot_share_the_blower_knob():
    settings = _front()
    settings = replace(settings, front_panel=replace(settings.front_panel, valve_knob_channel=2))
    assert SettingsIssue.VALVE_KNOB_CHANNEL_REPEATED in validate_settings(settings)


def test_valve_knob_must_exist_on_the_board():
    settings = _front()
    settings = replace(settings, front_panel=replace(settings.front_panel, valve_knob_channel=6))
    assert SettingsIssue.VALVE_KNOB_CHANNEL_OUT_OF_RANGE in validate_settings(settings)


def test_valve_knob_is_ignored_without_a_valve():
    settings = _front(valve=ValveSettings(actuator=ActuatorKind.NONE))
    settings = replace(settings, front_panel=replace(settings.front_panel, valve_knob_channel=2))
    assert SettingsIssue.VALVE_KNOB_CHANNEL_REPEATED not in validate_settings(settings)


def front_panel_settings():
    return replace(
        InstrumentSettings(),
        pins=PinSettings(hall_connected=True, hall=5),
        blower=BlowerSettings(connected=True, pwm_pin=6, knob_channel=2),
        front_panel=FrontPanelSettings(display_connected=True, valve_knob_connected=True, valve_knob_channel=3),
    )


def wire_ends(plan):
    return {(wire.start.label, wire.end.label): wire.role for wire in plan.wires}


def test_hall_sensor_takes_rails_and_its_pin():
    ends = wire_ends(wiring_plan(front_panel_settings()))
    assert ends[("cable amarillo del YF-S201", "pin 5 del Arduino")] is WireRole.HALL
    assert ends[("cable rojo del YF-S201", "riel + de abajo (col. 16)")] is WireRole.POWER
    assert ends[("cable negro del YF-S201", "riel − de abajo (col. 17)")] is WireRole.GROUND


def test_blower_knob_and_rc_filter_feed_the_driver():
    plan = wiring_plan(front_panel_settings())
    ends = wire_ends(plan)
    assert ends[("j26", "A2 del Arduino")] is WireRole.KNOB
    assert ends[("pin 6 del Arduino", "a9")] is WireRole.BLOWER
    assert ends[("e7", "VR del driver BLDC")] is WireRole.BLOWER
    assert ends[("riel − de arriba (col. 3)", "GND del driver BLDC")] is WireRole.GROUND
    filters = {component.label: component.terminals for component in plan.components}
    assert (Hole("c", 9), Hole("c", 7)) in {component.terminals for component in plan.components}
    assert filters["10 µF"] == (Hole("b", 7), Rail("bottom", "-", 7))
    assert filters["Potenciómetro 10 kΩ"] == (Hole("f", 25), Hole("f", 26), Hole("f", 27))
    assert plan.blower


def test_valve_knob_takes_the_top_rails_and_its_analog_input():
    plan = wiring_plan(front_panel_settings())
    ends = wire_ends(plan)
    assert ends[("j16", "riel + de arriba (col. 16)")] is WireRole.POWER
    assert ends[("j18", "riel − de arriba (col. 18)")] is WireRole.GROUND
    assert ends[("j17", "A3 del Arduino")] is WireRole.VALVE_KNOB
    knobs = [component.terminals for component in plan.components if component.kind is ComponentKind.POTENTIOMETER]
    assert (Hole("f", 16), Hole("f", 17), Hole("f", 18)) in knobs
    assert plan.valve_knob
    no_valve = replace(front_panel_settings(), valve=ValveSettings(actuator=ActuatorKind.NONE))
    assert not wiring_plan(no_valve).valve_knob
    assert WireRole.VALVE_KNOB not in {wire.role for wire in wiring_plan(no_valve).wires}


def test_valve_knob_alone_bridges_the_rails():
    panel = FrontPanelSettings(valve_knob_connected=True)
    settings = replace(InstrumentSettings(), pins=PinSettings(paddle_connected=False), front_panel=panel)
    wires = {(wire.start, wire.end) for wire in wiring_plan(settings).wires}
    assert (Rail("bottom", "+", 1), Rail("top", "+", 1)) in wires
    assert (Rail("bottom", "-", 2), Rail("top", "-", 2)) in wires


def test_display_uses_i2c_pins_and_rails():
    ends = wire_ends(wiring_plan(front_panel_settings()))
    assert ends[("SDA de la pantalla", "SDA del Arduino")] is WireRole.DISPLAY
    assert ends[("SCL de la pantalla", "SCL del Arduino")] is WireRole.DISPLAY
    assert ends[("GND de la pantalla", "riel − de abajo (col. 5)")] is WireRole.GROUND
    assert ends[("VCC de la pantalla", "riel + de abajo (col. 6)")] is WireRole.POWER


def test_blower_bridges_the_rails_without_paddles():
    settings = replace(front_panel_settings(), pins=PinSettings(paddle_connected=False))
    plan = wiring_plan(settings)
    assert (Rail("bottom", "+", 1), Rail("top", "+", 1)) in {(wire.start, wire.end) for wire in plan.wires}
    assert plan.breadboard


def test_chart_range_needs_a_maximum_above_the_minimum():
    flat = replace(InstrumentSettings(), chart=ChartSettings(True, 5.0, 5.0))
    assert SettingsIssue.INVALID_CHART_RANGE in validate_settings(flat)
    assert validate_settings(replace(InstrumentSettings(), chart=ChartSettings(True, 0.0, 50.0))) == []


def test_blower_without_knob_keeps_the_driver_but_drops_the_potentiometer():
    blower = BlowerSettings(connected=True, pwm_pin=6, knob_channel=2, knob_connected=False)
    plan = wiring_plan(replace(InstrumentSettings(), blower=blower))
    assert plan.blower
    assert not plan.blower_knob
    assert all(component.kind is not ComponentKind.POTENTIOMETER for component in plan.components)
    assert all(wire.role is not WireRole.KNOB for wire in plan.wires)


def test_calibration_follows_whether_the_yf_s201_is_in_the_line():
    from needle_valve_instrument.domain.settings import Fluid, FluidCalibrations

    alone = CalibrationSettings(reference=ChannelCalibration(0.0545))
    together = CalibrationSettings(reference=ChannelCalibration(0.0731))
    calibrations = FluidCalibrations(gas=alone, gas_with_hall=together)
    measurement = MeasurementSettings(fluid=Fluid.GAS)
    settings = replace(InstrumentSettings(), calibrations=calibrations, measurement=measurement)
    assert settings.calibration == alone
    with_hall = replace(settings, pins=replace(settings.pins, hall_connected=True))
    assert with_hall.calibration == together


def test_rate_offset_shifts_the_flow_and_never_goes_negative():
    paddles = ChannelCalibration(0.258, offset_hz=-32.0)
    assert paddles.flow_ml_s(63.1) == pytest.approx((63.1 + 32.0) / 0.258)
    assert paddles.flow_ml_s(0.0) == 0.0
    assert ChannelCalibration(0.5, offset_hz=10.0).flow_ml_s(4.0) == 0.0
