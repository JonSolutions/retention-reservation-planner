# Model contract: contingent distribution-restoration playbook

This task defines a finite-horizon offline policy-synthesis model for distribution-system service restoration. The data are deterministic synthetic regression instances representing latent damage/availability scenarios, temporary feeder-condition classifications, precommitted restoration resources, delayed field-verification results, and a bounded menu of pre-certified restoration procedures. The compact JSON schema is an exact software contract for the benchmark; it abstracts the physical power-flow layer so the grader can verify the complete contingent policy exactly.

The input has `format_version = 1`; it also supplies the per-stage `playbook_limit` array. Scenario order, stage order, action order and identifier strings are significant. All costs and weights are integers. A valid instance always has at least one feasible complete policy.

## Chronology and information

There are stages `t = 0 .. horizon-1` and a fixed list of latent restoration scenarios. Exactly one damage/availability trajectory is realized, but a policy may use only the information that is valid in the current operating record.

At the beginning of stage `t`, before choosing an action, the controller knows the current **record**:

- `x`: the current feeder/field-condition code `raw[t][scenario]`;
- `m`: the one-stage retained memo token, or no token;
- `d`: an audit result revealed now, written as `audit_id:value`, or none;
- `p`: an audit that is still pending, written as `audit_id:sampled_plan`, or none;
- `r`: the reservation chosen at the previous stage (`OPEN` initially);
- `b`: the remaining audit-launch budget.

The current condition code and a due field-verification result are interval-specific. After the stage action they are stale and unavailable to later decisions unless the selected memory code encodes an approved summary into the next memo token. The memo itself lasts exactly one subsequent decision stage and is then replaced by the new memo produced by that stage's action.

Stale condition classifications are not part of the controller's current information. Consequently, if histories that were distinguishable earlier produce the same record later, they are the **same decision state** and must use one common action from then on. A policy may not condition on how that record was reached.

At stage 0 the reservation is `OPEN`, the memo, due result and pending audit are absent, and the audit budget is `initial_audit_budget`. Scenarios with different stage-0 condition codes therefore begin in different records.

## Reservations, actions, and the stage-wide playbook limit

`plans` lists restoration action-template identifiers. Each entry in `reservations` gives a reservation id and the plans that reservation permits at the next decision stage.

`playbook_limit[t]` is a positive integer. Across **all reachable records at stage `t`**, the complete policy may use at most that many distinct action ids. This is an ex-ante restoration-procedure certification/preparation constraint: branches are mutually exclusive at execution time, but the control center can pre-clear only a bounded menu of distinct stage procedures. Reusing the same action id at many records counts once. The limit is applied to the set of action ids appearing anywhere in the stage-`t` policy frontier, not separately to each record or scenario.

At a record, choose exactly one entry from `actions[t]`. An action supplies:

- `id`;
- the current `plan`;
- `next_reservation`, a crew/mobile-resource commitment that will restrict the restoration plan at stage `t+1`;
- a `memory` code;
- either an `audit` id or `null`;
- integer `fixed_cost`.

The current plan is feasible only if it belongs to `allowed_plans` for the record's current reservation. The `next_reservation` is chosen **before** the stage `t+1` condition update is observed; it cannot be revised after that update.

Launching a field verification consumes one unit of the remaining budget. It is infeasible if `b = 0` or if `t+2 >= horizon`, because such a result would never be observed during the planning horizon.

The immediate cost in latent scenario `w` is

`plan_cost[t][w][plan_index] + fixed_cost`.

No expectation, risk aggregation or other averaging is applied at the stage level. Scenario costs remain separate until the complete policy is evaluated.

## One-stage retained memo

A memory code is either a forgetting code (`forget = true`) or gives integers `bias`, `raw_coeff`, `memo_coeff`, `due_coeff`, and positive `modulus`.

For a non-forgetting code define

- `memo_term = 0` if the current memo is absent, otherwise `m + 1`;
- `due_term = 0` if no audit result is due now, otherwise `due_value + 1`.

The memo visible at stage `t+1` is

`(bias + raw_coeff*x + memo_coeff*memo_term + due_coeff*due_term) mod modulus`.

A forgetting code produces no next memo.

The identity of a due audit is visible in the current record, even though the memory formula uses only its numeric result.

## Delayed field-verification results

A field verification launched at stage `t` is sampled under the **current restoration plan chosen at stage `t`**. Its result is not observed at stage `t+1`; during that stage the controller only knows the pending descriptor `audit_id:sampled_plan`.

At stage `t+2` its result is revealed. If audit `q` was launched while plan `Pj` was used, then in latent scenario `w` the revealed integer is

`audits[q].results[j][w]`.

The sampled plan/configuration is fixed at launch. Later restoration actions do not alter the pending verification's meaning. After revelation, the audit is no longer pending and its result is interval-specific like the current condition code.

Because at most one action is taken per stage and every audit has delay two, a valid record contains at most one due result and at most one still-pending audit.

## Transition to the next stage

For every latent scenario compatible with the current record and selected action:

1. add the immediate cost;
2. compute the new memo from the current record and the selected memory code;
3. replace the reservation with `next_reservation`;
4. decrement the audit budget if a new audit was launched;
5. the current pending audit, if any, becomes the due result at the next stage using its stored sampled plan;
6. an audit launched now becomes the next stage's pending descriptor;
7. set the next condition code to `raw[t+1][w]`.

After all current records transition, any scenarios that produce identical next records are indistinguishable and belong to one next-stage decision state. This is true even if they came from different current records.

## Exact record string

The canonical record string used in the output is

`x=<raw>|m=<memo-or->|d=<due-or->|p=<pending-or->|r=<reservation>|b=<budget>`

where

- absent memo is `-`;
- absent due result is `-`, otherwise `audit_id:value`;
- absent pending audit is `-`, otherwise `audit_id:sampled_plan`.

Examples:

`x=1|m=-|d=-|p=-|r=OPEN|b=1`

`x=0|m=2|d=Q1:0|p=Q0:P2|r=R01|b=0`

## Complete policy and reachability

The submitted policy contains one entry for every decision record reachable under the submitted policy from at least one latent scenario, and no unreachable entries.

Each entry is

```json
{
  "stage": 2,
  "record": "x=0|m=2|d=Q1:0|p=-|r=R01|b=0",
  "scenarios": ["w0", "w3"],
  "action": "A21"
}
```

`scenarios` is the set of latent scenarios that occupy that record under the policy. List them in original input order.

Sort policy entries first by numeric `stage`, then lexicographically by `record`. The same `(stage, record)` may appear only once. Histories that have merged into one record must not be emitted as separate policy entries.

## Objective

For a complete policy let `C[w]` be its accumulated integer cost in scenario `w`, and let `reference_cost[w]` and positive integer `weight[w]` come from the scenario table.

The policy is compared lexicographically by the three quantities

1. `max_w (C[w] - reference_cost[w])`;
2. `sum_w weight[w] * C[w]`;
3. the canonical JSON serialization of the complete policy list.

The first quantity is the maximum regret relative to the scenario-specific restoration reference cost. The second is the weighted total cost. The third provides a deterministic tie-break only after both numerical criteria are exactly equal.

The policy JSON used for the tie-break and digest is serialized with object keys sorted and separators `(',', ':')`, with no additional whitespace.

This objective is defined only for the **complete policy**. Do not replace it by a stagewise expectation, stagewise worst case, or any other local risk operator.

## Output

Write one JSON object:

```json
{
  "format_version": 1,
  "objective": {
    "max_regret": 12,
    "weighted_cost": 345
  },
  "scenario_costs": [21, 17, 30],
  "policy": [ ... canonical reachable entries ... ],
  "policy_sha256": "..."
}
```

All objective values and scenario costs are integers. `scenario_costs` uses original scenario order. `policy_sha256` is the lowercase SHA-256 hexadecimal digest of the canonical policy JSON described above.

The output must be deterministic and must describe the globally optimal legal policy under the exact information-retention, reservation and delayed-audit chronology above.
