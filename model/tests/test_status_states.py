"""The status file as the guest's console showed it (spec: ticket 13): after the replay it shows
each action as the event log fired it, and every state a busy reader read during the replay was
whole, each action either not fired or fired as the event log has it, and never unfired once fired.
The event log and console text here are written by hand."""
import status_states
from log_text import parse

EVENTS = parse("""\
t=71.670    actiond  FIRE       action=alarm cause=forecast p=0.311 mono_ns=1
t=80.796    actiond  FIRE       action=elevator cause=override measured_g=0.1 mono_ns=2
""")

NONE = "alarm     not fired|elevator  not fired|exits     not fired|gas       not fired"
ALARM = ("alarm     fired at t=71.670 by the forecast: strong-shaking probability 0.311|"
         "elevator  not fired|exits     not fired|gas       not fired")
BOTH = ("alarm     fired at t=71.670 by the forecast: strong-shaking probability 0.311|"
        "elevator  fired at t=80.796 by the override: measured shaking 0.1 g|"
        "exits     not fired|gas       not fired")


def console(states, after=BOTH):
    return ("headstart: states read\n" + "".join(s + "\n" for s in states)
            + "headstart: end of states\nheadstart: status after the replay\n"
            + after.replace("|", "\n") + "\nheadstart: done 0\n")


def test_whole_states_in_order_and_the_final_status_pass():
    assert status_states.problems(EVENTS, console([NONE, ALARM, BOTH])) == []


def test_a_state_with_a_firing_the_log_does_not_have_is_torn():
    torn = ALARM.replace("t=71.670", "t=0.000")
    found = status_states.problems(EVENTS, console([NONE, torn, BOTH]))
    assert len(found) == 1 and "alarm" in found[0]


def test_an_action_unfired_after_it_fired_is_a_problem():
    found = status_states.problems(EVENTS, console([NONE, BOTH, ALARM]))
    assert len(found) == 1 and "elevator" in found[0]


def test_a_final_status_unlike_the_log_is_a_problem():
    found = status_states.problems(EVENTS, console([NONE, ALARM, BOTH], after=ALARM))
    assert len(found) == 1 and "after the replay" in found[0] and "elevator" in found[0]


def test_a_console_without_states_checks_the_final_status_alone():
    text = "headstart: status after the replay\n" + BOTH.replace("|", "\n") + "\nheadstart: done 0\n"
    assert status_states.problems(EVENTS, text) == []
