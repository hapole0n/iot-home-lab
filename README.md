English | [Polski](README.pl.md)

# iot-home-lab

![A small house from sunset to half past ten. The porch lamp and the garden lamp go on by rules, the scene log fills line by line, beside it two photos of the real relays, off and on](docs/assets/banner.webp)

![Four rules for one porch lamp. At 22:00:00 the lamp goes on and a person with a capybara steps out, at 22:00:01 it is dark and only their eyes are left. The checker names the two rules. In the other order the lamp stays on for 23 and a half hours](docs/assets/conflict.webp)

[![CI](https://github.com/hapole0n/iot-home-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/iot-home-lab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-000080)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-008080)

One rule switches the porch lamp on at 22:00, for the walk with the dog. Another one runs the scene "Good night" at 22:00, and that scene switches the porch off. In the list of a home application both look harmless. This program reads the rules from a text file, runs a virtual home for a whole year and names the rules that contradict each other.

**In the film the lamp goes on at 22:00:00 and off at 22:00:01. If the same two commands arrive in the other order, it stays on for 23 and a half hours, every day: 77.1 instead of 10.8 kWh a year for a lamp of 9 W.** The house, the rules and the lamp are invented and simulated. The dog is a capybara.

## The real relays

![Five photos of two white relays and a telephone, turned so that the relays stand still. Beside the blue lamp of DUALR2 a second one goes on, red, green or yellow-green, on POWR2 a red one when it is on](docs/assets/relays.webp)

In November 2026 our group set up two Wi-Fi relays in the laboratory of building management systems: a Sonoff POWR2, which measures power, and a DUALR2 with two channels. The application eWeLink on a telephone controlled them with a schedule, timers, a loop, scenes for sunset and sunrise, a notification and by voice. The photos show how to read the lamps on the housings. On DUALR2 the second lamp is red for channel 1, green for channel 2, yellow-green for both. On POWR2 red means on.

| | What |
|---|---|
| Seen in class | states and lamps of both relays, the schedule, two timers, four manual and four automatic scenes, nine lines of the scene log |
| Measured in class | 232.41 V and 231.77 V, 0 W and 0 A, because nothing was connected to the output |
| Calculated | sunrise, sunset, every run of the virtual home, every kWh on this page |
| Assumed | lamps of 9 W and 6 W, a heater of 1000 W, a washing machine in three steps, one second between two switches of a relay, 1.10 PLN for a kWh |

## The laboratory, played again

![On the left a photo: both relays and the telephone, POWR2 is on after the schedule of 15:12. Below it the schedule and two timers. On the right the list of scenes and the scene log with nine lines](docs/assets/telephone.jpg)

This is what our telephone showed, its language is Ukrainian. The status lines under the windows translate the main things.

![Above: screenshots and photos on a time axis from 15:05 to 15:40 with the schedule at 15:12 and the sunset at 15:26. Below: the scene log beside the log of the virtual home, two notifications are missing in the real log](docs/assets/class_log.png)

The rules from the screenshots are in [examples/class.rules](examples/class.rules). The log gives eight moments when POWR2 was switched on, and in the same moments the button of the virtual POWR2 is pressed. All nine lines of the log follow from the rules. When "Power double off" was added is not on a screenshot. I took 15:36 from the same log. The virtual home also runs two scenes that the log does not have: "Notification" at 15:36:40 and 15:36:49. "Power double off" ran in these seconds, and both scenes wait for the same thing, that POWR2 is switched on. The screenshots do not say why the notification is missing.

The report says that we have no result of the scene "Sunset OFF". Now I can say when it was due. The sun set at 15:26:03. At 15:24 there was no automatic scene in the application yet, at 15:30 "Sunset OFF" was there, and the visible part of the log begins at 15:31.

The checker has three remarks about our rules:

- "Schedule 15:12" switches POWR2 on every day, but "Sunrise ON" has done it hours before. In a year it runs 365 times and changes nothing.
- The timer "off in 15 h 17 min" has a grey switch on the screenshot. I read it as switched off, then it never runs.
- "Power double off" switches off two channels that no other rule ever switches on. It only works after somebody has pressed a button, as we did.

With "Sunrise ON" and "Sunset OFF" a lamp would be on for 4479 hours a year, all of them by day. The other way round it is 4273 hours, all in the dark. The report of our group already says that outdoor lamps need it that way.

## Five mistakes in one evening

`homerules check examples/evening.rules` runs 13 rules for a year:

| Finding | Rules | What happens |
|---|---|---|
| error, conflict | Bedtime + Dog walk | both switch the porch at 22:00, on 365 days the order decides whether it stays on |
| error, order | Bedtime + Garden light | from 12 June to 8 July the lamp goes on after bedtime instead of before |
| error, loop | Stairs saver + Never dark | one rule switches the stairs off after 3 minutes, the other one on again after 10 seconds, without end |
| warning, twice | Warm morning + Warm bathroom | the same rule under two names |
| warning, never | Guests | its date is over |

A sixth line is only a note: "Washer ready" waits for somebody at the button of the washing machine. The repaired file [examples/evening-fixed.rules](examples/evening-fixed.rules) has no errors and no warnings.

At the assumed price the porch lamp costs 11.83 PLN a year in the order of the file and 84.76 PLN in the other one. POWR2 could measure that, but in class its output was empty.

![One day in June. With the mistakes the garden light is on for the whole day, the porch for one second at 22:00 and the stairs switch every three minutes. With the repaired rules all lamps are on only in the evening](docs/assets/day.png)

## Why the garden light stays on in June

![The year 2027 as a picture, one column for each day from noon to noon. The yellow area is the garden light. It gets shorter towards summer, and from 12 June to 8 July it fills the whole day](docs/assets/year.webp)

"Garden light" goes on 1 hour and 15 minutes after sunset, "Bedtime" switches it off at 22:00. For 338 days of the year this is right. In June the sun sets in Lublin so late that sunset plus 1:15 comes after 22:00. Then "off" comes first, "on" follows up to five minutes later, and the next "off" comes at 22:00 of the next day. In these 27 days the lamp is on for 647 hours, in the other 338 days together for 923.

Somebody who tries the rules in December sees nothing of this. That is why the checker compares the order of every such pair on every day of the year.

Sunrise and sunset are calculated in [sun.py](src/homerules/sun.py) with the equations of the NOAA solar calculator. All 730 events of 2027 were compared with PyEphem, which uses another theory: the largest difference is 4.1 seconds.

![Difference between the NOAA formula and PyEphem in seconds, between minus 4.1 and plus 3.4](docs/assets/sun.png)

Two nights a year have their own tests. On 28 March 2027 the time from 2:00 to 3:00 does not exist, a rule for 2:30 runs at 3:30. On 31 October 2:30 comes twice, the rule runs once.

## After a power cut

![Three maps of hours and months. With the memory "on" the garden light is wrong after most cuts. With "last" it is wrong only when the cut hides a command: after a hidden "off" of 22:00 it stays on for 18 to 23 hours, after a hidden "on" it is dark for 2 to 4 hours](docs/assets/power_cut.png)

A relay can come back switched off, switched on or in its last state. The virtual home had 288 cuts of ten minutes, and for each of them the program counts how long the garden light of the repaired file is in the wrong state during the next day. "Off" gives 0.29 hours on average, "on" 9.38 and "last" 0.88. "Last" sounds best, but if the cut hides the command of 22:00, the lamp is on until the next evening, 23.2 hours in June. The report has no test of a power cut, so I do not know what the two relays do.

## How it works

```mermaid
flowchart LR
    F[rules in a text file] --> P[parser]
    P --> A[virtual home, order of the file]
    P --> B[virtual home, other order]
    S[sunrise and sunset] --> A
    S --> B
    A --> L[two logs of a year]
    B --> L
    L --> C[checker]
    P --> G[which rule starts which] --> C
    C --> R[findings]
```

The virtual home has a queue of events and a clock that jumps from one event to the next. A year of the 13 rules takes about a second. The checker reads the logs, so it also finds a command that is hidden in a scene of a scene. Circles are searched in the text first and then tried out, because many of them stop by themselves.

A line of the file is a rule:

```text
relay  porch   load 9 W   after-cut last   gap 1 s
scene  "Good night"                                  -> porch off, garden off
rule   "Porch at dusk"  at sunset                    -> porch on
rule   "Bedtime"        at 22:00 mon-fri             -> run "Good night"
rule   "Watering"       every 10m from 18:00 to 19:00 -> garden on, garden off after 4m
rule   "Stairs saver"   when stairs on for 3m        -> stairs off
rule   "Washer ready"   when washer below 5 W for 3m -> notify "The washer is ready"
```

## Run it

Python 3.11 or newer.

```bash
git clone https://github.com/hapole0n/iot-home-lab
cd iot-home-lab
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
homerules check examples/evening.rules
homerules day examples/evening.rules --from 2027-06-18
homerules run examples/class.rules --from 2026-12-01 --days 2
homerules cut examples/evening-fixed.rules garden
homerules sun 2027-06-21
```

`homerules check` ends with code 1 when there is an error, so it can be used in a script. The tests need `pip install -e ".[dev]"`, then `pytest`.

The numbers of this page are in [results.json](results.json), made by `python tools/results.py` (needs `".[dev]"` too, because of PyEphem). With `pip install -e ".[pictures,dev]"` the pictures can be drawn again: `python tools/charts.py`, `python tools/films.py draw`, `python tools/films.py webp` (needs `img2webp` from libwebp). The films in full size are in the [release](https://github.com/hapole0n/iot-home-lab/releases/tag/v1.0.0).

## What went wrong and what I changed

| What | Now |
|---|---|
| In the first version of the example the porch lamp was on all evening. "Dog walk" changed nothing, and the checker reported the example of this page as useless | "Porch saver" switches the lamp off at 21:30, as somebody who saves energy would do |
| One mistake gave two findings: the circle on the stairs was also a conflict, the double rule was also useless | one mistake, one finding, with a test |
| Two screenshots of the timers looked like a timer that was added twice. The clock in the corner says 15:16 and 15:18, it is the same list | the example of a double rule is in the invented flat, the laboratory has none |
| All frames of a film were in memory at once, 526 MB for the longest one, and the system stopped a program | every frame goes to the disk at once |
| On the photos the name of the maker was painted over line by line, and halves of letters stayed | the whole print of the housings is painted over |

## Structure

```text
src/homerules/   rules.py (text file), engine.py (virtual home), check.py (checker), sun.py, powercut.py, classlog.py, cli.py
examples/        evening.rules, evening-fixed.rules, class.rules
data/            scene log and time line read from the screenshots
coursework/      ten screenshots and eight parts of the report of our group (in Polish)
tests/           the tests
tools/           numbers, charts, films, and the drawing kit for the windows
```

## Limitations

- I do not know in which order the real application runs two scenes of the same second. The checker tries both orders.
- The rules know relays, time, sun and power. There are no motion sensors, no dimmers and no conditions joined with "and".
- The checker does not press buttons. What only happens after somebody has pressed one at a certain moment stays unseen.
- A chain of rules is stopped after 40 steps. In the picture of the day the stairs therefore stop at 18:03, in a real home they would go on.
- The horizon is flat. A house in a valley sees the sun later.

## About

Third laboratory of the course Building management systems, master's degree at Lublin University of Technology, 30 November 2026. The group: Oleh Kropyva, Illia Lipsha, Ihor Paukov and Fedorchuk. The package, the checker and the films are from December 2026.

The files in `coursework/` were put into git in December 2026, each commit carries the date of its file. Everything else carries the day on which it was written. On the photos the print of the housings, the name of the maker on the screen of the telephone, the advertisements of the application and two icons in the status bar are painted over.

Other laboratories of the same course: [cctv-planner](https://github.com/hapole0n/cctv-planner), [radio-433-lab](https://github.com/hapole0n/radio-433-lab), [zigbee-button-lab](https://github.com/hapole0n/zigbee-button-lab).

The code has the [MIT licence](LICENSE). It does not cover the photos, the screenshots and the report of the group. The fonts are under the SIL Open Font License. Contact: mail@kropyva.com
