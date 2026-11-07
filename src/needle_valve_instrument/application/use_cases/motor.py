from dataclasses import replace

from needle_valve_instrument.application.use_cases.settings_management import save_settings
from needle_valve_instrument.domain.valve import steps_per_turn


def jog_motor(link, steps):
    if link is not None and link.supports_valve_motion:
        link.jog_motor(steps)


def jog_motor_turns(link, settings, turns):
    jog_motor(link, round(turns * steps_per_turn(settings.valve)))


def change_step_interval(link, store, settings, interval_us):
    motor = replace(settings.valve.motor, step_interval_us=interval_us)
    updated = save_settings(store, replace(settings, valve=replace(settings.valve, motor=motor)))
    if link is not None and link.supports_valve_motion:
        link.set_step_interval(interval_us)
    return updated
