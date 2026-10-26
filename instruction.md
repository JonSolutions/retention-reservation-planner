# retention-reservation-planner

Implement `/app/planner/src/planner.py` for an offline distribution-restoration policy-synthesis job. The command must remain:

`/app/planner/bin/planner INPUT_JSON OUTPUT_JSON`

Read `/app/MODEL.md` for the complete input, chronology, feasibility, objective, canonical-policy, and output rules. The JSON fixtures model a control center choosing restoration action templates under uncertain feeder conditions. Current telemetry is valid for the current decision only unless an approved summary is carried forward; resource reservations are committed before the next condition update; field-verification results arrive later and remain tied to the restoration plan under which they were sampled; and each stage has a limit on the distinct action templates that may be pre-certified across all reachable operating records.

Your program must return the globally optimal legal contingent policy for every valid instance. If earlier operating histories later have the same currently valid record, they are indistinguishable and must use the same action. The objective is defined on the complete policy: first minimize maximum scenario regret relative to the supplied scenario reference cost, then minimize weighted total scenario cost, then apply the canonical policy serialization as the deterministic tie-break.

A small synthetic regression instance is available at `/app/public/case.json`; `/app/public/check_public.py` is only a smoke test. Hidden fixtures use different restoration scenarios, observation-aging patterns, resource commitments, delayed inspections, and policy-wide certification limits.

Only `/app/planner` is preserved as the submitted artifact. The environment provides Python 3.13 and the standard library. Do not rename the executable or change its two arguments. Keep output deterministic. Each hidden invocation is limited to 14 CPU seconds, 2 GiB address space, 8 processes, 64 file descriptors, and an 8 MiB output file.

You have 14400 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
