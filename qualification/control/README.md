# Single-driver handoff qualification for #23

Run `go test -race -cover ./...` here with Go 1.22 or later. This standalone reference uses simulated time and a fake synchronous sender. It is not linked to the SDK. There is no remote listener or hardware path.

Use one non-copyable seat per verified target and physical connection, shared by every caller. Serialize events, including timers. Start view-only. A trusted local authority must resolve caller identity and grant a bounded permit. Display target, driver role and name, expiry, pending cleanup and STOP state to every viewer. Keep nested targets independent. An outer grant conveys no inner control. The local operator can preempt without the old driver's cooperation.

On focus loss, disconnect, revoke, timeout or takeover, discard queued work and revoke before issuing neutral reports. Only a trusted backend may acknowledge both keyboard and pointer release for the revoked generation. Hold if either is unknown. A local emergency stop must bypass the remote queue, latch and require explicit local reset. After reset or reconnect start view-only. Never replay pending actions. Do not equate transport delivery with target receipt.

The harness exercises policies under serialized calls. It cannot interrupt a blocked sender, authenticate a caller, observe physical key state or establish target receipt. A native integration still needs an independent stop path, timed expiry while idle, visible driver indicators, bounded writes, and cleanup tested against an isolated receiver. Do not route real input through this experiment.

Branch comparison at review time: #7 overlaps #39 on SDK, SDK tests, README and project status. #13 also touches the SDK. Keep discovery and keyboard tests independent. Verify changing video on USB 3 before considering input. Keep #38 open until hardware evidence exists.
