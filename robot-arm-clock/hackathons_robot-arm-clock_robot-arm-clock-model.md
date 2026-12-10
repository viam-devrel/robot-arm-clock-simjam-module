# Model hackathons:robot-arm-clock:robot-arm-clock-model

Draws the time on a wall of 24 simulated arms (four digits of six arms each), and drops a "seconds block" once a second while the clock runs.

## Configuration

```json
{
  "world": "sim-world",
  "timezone": "America/New_York",
  "autostart": true
}
```

### Attributes

| Name        | Type    | Inclusion | Description |
|-------------|---------|-----------|-------------|
| `world`     | string  | Optional  | The generic component that moves the props. Default `sim-world`. |
| `timezone`  | string  | Optional  | An IANA time zone name. Default: the machine's local time. |
| `autostart` | boolean | Optional  | Start the clock as soon as the service starts. Default `false`. |

The service also depends on the arms `d1-arm-1` through `d4-arm-6`.

## DoCommand

| Command | Does | Returns |
|---------|------|---------|
| `{"command": "start"}` | Starts the clock. | `{"running": true}` |
| `{"command": "stop"}` | Stops the clock. | `{"running": false}` |
| `{"command": "show", "text": "12:34"}` | Stops the clock and draws the text. | `{"showing": "12:34"}` |
| `{"command": "status"}` | Reports what the clock is doing. | `{"running": ..., "showing": ...}` |
| `{"command": "reset"}` | Stops the clock, parks the fill bars and the seconds block, and sends every arm to all-zero joints. | `{"reset": true, "running": false, "run_time_s": ...}` |
| `{"command": "run"}` | Stops the clock, draws the current time once, drops the seconds block once, then reads back every arm's joints to check them. | `{"passed": ..., "summary": "...", "metrics": {...}}` |

`run` passes when every joint is within 1 degree of its target. Its metrics are `text`, `show_time_s`, `run_time_s`, `arms_checked`, `segments_drawn`, `fill_bars_placed`, `max_joint_error_deg` and `arms_off_target`.
