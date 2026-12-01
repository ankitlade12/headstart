# A reset command re-arms Headstart; there is no automatic re-arm

One reset command clears every latch and re-arms the trigger, and `run_demo` sends it before each replay.

This decision is about Events. A withdrawn trigger never started one, so the trigger re-arms itself once that signal settles, with no reset involved.

The automatic re-arm after 60 s of quiet is dropped, for four reasons:

- No goal or check needed it.
- "Quiet" had no definition.
- A sensor that stops during shaking would read as quiet. OpenEEW sensors do stop mid-shaking, so this would release the elevator and relock the exits during the earthquake.
- Relocking exits during an evacuation is a life-safety choice this demo cannot justify.

## Consequences

- The README says a live deployment needs a reset policy.
- The gas valve differs from the other actions in cost (a higher threshold and trip level), not in how it is reset.
