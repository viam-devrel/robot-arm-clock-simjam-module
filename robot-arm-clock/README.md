# Module robot-arm-clock

Draws the time on a wall of 24 simulated arms, four digits of six arms each. While the clock runs, it redraws the time whenever the minute changes and drops a "seconds block" once a second.

## Models

This module provides the following model:

- [`hackathons:robot-arm-clock:robot-arm-clock-model`](hackathons_robot-arm-clock_robot-arm-clock-model.md): a generic service that drives the clock.

## Configuration

```json
{
  "world": "sim-world",
  "timezone": "America/New_York",
  "autostart": true
}
```

| Name        | Type    | Inclusion | Description |
|-------------|---------|-----------|-------------|
| `world`     | string  | Optional  | The generic component that moves the props. Default `sim-world`. |
| `timezone`  | string  | Optional  | An IANA time zone name. Default: the machine's local time. |
| `autostart` | boolean | Optional  | Start the clock as soon as the service starts. Default `false`. |

The service also depends on the arms `d1-arm-1` through `d4-arm-6`.

## DoCommands

Every command takes a `"command"` key.

| Command | What it does | Returns |
|---------|--------------|---------|
| `{"command": "start"}` | Starts the clock. It redraws the time when the minute changes and drops the seconds block every second. | `{"running": true}` |
| `{"command": "stop"}` | Stops the clock and leaves the arms where they are. | `{"running": false}` |
| `{"command": "show", "text": "12:34"}` | Stops the clock and draws the text you give it. | `{"showing": "12:34"}` |
| `{"command": "status"}` | Reports whether the clock is running and what's on the wall. | `{"running": true, "showing": "12:34"}` |
| `{"command": "reset"}` | Stops the clock, puts the fill bars and the seconds block away, and sends every arm to all joints at 0. | `{"reset": true, "running": false, "run_time_s": 4.2}` |
| `{"command": "run"}` | Stops the clock and draws the current time once. It drops the seconds block once, then checks every arm is within 1° of where it should be. | `{"passed": true, "summary": "...", "metrics": {...}}` |

`show`, `reset` and `run` all stop the clock first. Send `start` afterwards to set it running again.

### Text for `show`

The text must make exactly four characters once any `:` is taken out. Each character can be a digit or a space, so `"12:34"`, `" 9:05"` and `"8888"` all work. Anything else returns an error.

### What `run` returns

```json
{
  "passed": true,
  "summary": "Showed 12:00 in 6.1s.",
  "metrics": {
    "text": "12:00",
    "show_time_s": 5.9,
    "run_time_s": 6.1,
    "arms_checked": 24,
    "segments_drawn": 19,
    "fill_bars_placed": 0,
    "max_joint_error_deg": 0.0,
    "arms_off_target": []
  }
}
```

`passed` is `false` when any joint is more than 1° from its target, and `arms_off_target` lists those arms. It is also `false` when drawing fails, and then `summary` gives the error.
