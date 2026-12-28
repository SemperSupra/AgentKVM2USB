# Rust handoff experiment

Run `cargo test --locked` in this directory. This is the Rust counterpart of the isolated model in #40. It is an executable specification for #23 and has no access to a device, viewer, network or transport.

Create one seat per connection. A trusted local authority ticks the monotonic clock even when idle, admits exactly one named driver after approval and checks the grant again before sending. Each grant has a distinct allocation. A grant cannot transfer to another seat or survive reacquisition by the same name. The model rejects gaps and duplicate sequence numbers.

For takeover, disconnect or focus loss call revoke immediately. Only the trusted receiver can attest that all keys and buttons are released for that old grant. Delayed or partial release keeps the seat blocked. Stop latches until local reset. A successful send establishes local delivery only.

The tests cover two producer types, independent nested seats, delayed cleanup, old acknowledgements, stop, expiry and failed delivery. Production still requires independent preemption of a blocked sender, target identity, visible ownership, actual receiver evidence and local consent. Do not equate this simulation with native enforcement.
