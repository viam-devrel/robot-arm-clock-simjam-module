# Robot arm clock

A wall of 24 simulated arms that draws the time, four digits of six arms each. While the clock runs, it redraws the time whenever the minute changes and drops a "seconds block" once a second.

| MuJoCo | Isaac Sim |
|---|---|
| ![The clock in MuJoCo showing 4:28](docs/img/clock-mujoco.png) | ![The clock in Isaac Sim showing 4:28](docs/img/clock-isaac.png) |

- Module in the Viam registry: [`hackathons:robot-arm-clock`](https://app.viam.com/module/hackathons/robot-arm-clock)
- Module source and full docs: [`robot-arm-clock/`](robot-arm-clock/README.md)
- Simulation world configs: [`mujoco.json`](mujoco.json) (MuJoCo) and [`isaac.json`](isaac.json) (Isaac Sim). Paste either into a machine's CONFIGURE → JSON.
- In `isaac.json` every arm sets `path_tolerance_delta_deg: 0.8`: the arms hang off a wall, so gravity holds joint 0 about 0.5° off target, just past Isaac's default 0.5° move tolerance.

## DoCommands

The `hackathons:robot-arm-clock:robot-arm-clock-model` generic service takes these commands. Every command has a `"command"` key.

| Command | What it does | Returns |
|---------|--------------|---------|
| `{"command": "start"}` | Starts the clock. It redraws the time when the minute changes and drops the seconds block every second. | `{"running": true}` |
| `{"command": "stop"}` | Stops the clock and leaves the arms where they are. | `{"running": false}` |
| `{"command": "show", "text": "12:34"}` | Stops the clock and draws the text you give it. | `{"showing": "12:34"}` |
| `{"command": "status"}` | Reports whether the clock is running and what's on the wall. | `{"running": true, "showing": "12:34"}` |
| `{"command": "reset"}` | Stops the clock, puts the fill bars and the seconds block away, and sends every arm to all joints at 0. | `{"reset": true, "running": false, "run_time_s": 4.2}` |
| `{"command": "run"}` | Stops the clock, draws the current time once, drops the seconds block once, then checks every arm is within 1° of where it should be. | `{"passed": true, "summary": "...", "metrics": {...}}` |

`show`, `reset` and `run` all stop the clock first. Send `start` afterwards to set it running again.

The text for `show` must make exactly four characters once any `:` is taken out, and each character must be a digit or a space: `"12:34"`, `" 9:05"` and `"8888"` all work.

See the [module README](robot-arm-clock/README.md) for configuration attributes and the full `run` output.
