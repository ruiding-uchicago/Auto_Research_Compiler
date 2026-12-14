# Routing and workflow planning

The router has two separate jobs. `evaluate.py` scores whether a question was sent to a
relevant engine and whether that engine then produced a usable result. `workflow_planner.py`
constructs the legal typed handoff graph needed to reach one target engine. Neither tool
turns a solver verdict into evidence that the chosen solver answered the user's question.

## Question routing

```sh
python3 -B router/evaluate.py --router dimensional
python3 -B router/evaluate.py --router keyword
python3 -B router/evaluate.py --decisions router/agent_decisions_83.json
```

The 83-question set contains ordinary requests and deliberate traps for wrong quantities,
wrong regimes, unsupported basis changes, and required abstentions. The retained baseline
below was measured on the 37-engine registry:

| strategy | combined score | wrong-engine choices |
|---|---:|---:|
| dimension-only | 58% | 30 |
| keyword | 83% | 5 |
| recorded agent decisions | 92% | 0 |

On the 49-engine registry the recorded agent decisions still make no wrong-engine
choice, while the keyword router makes more, because several newer engines share
vocabulary with older ones (for example, impedance questions now also match
`oxide_stack_eis`). The commands above score the current registry.

The score is not an LLM benchmark in isolation: the labelled question supplies relevance,
while the live lane supplies execution, dimension, and verdict evidence. A physically
self-consistent result from an irrelevant engine scores zero.

`capability.py` derives its index from the live engine registry and worker outputs. It
includes secondary observables, typed semantics, content-addressed artifact roles, hard
domains, recommended ranges, and declared exclusions. Continuous fractions are not marked
as enum codes.

## Workflow planning

```sh
python3 -B router/workflow_planner.py --target devsim_fet
python3 -B router/workflow_planner.py --target ruptura_column
```

The planner emits direct semantic edges, named model-form adapters, artifact edges,
required context attestations, unresolved dependencies, ambiguities, and cycles. A
`structurally_resolved` plan means only that every declared required dependency has one
legal provider. It does not choose numerical parameters, merge repeated analyte/state
instances, invent missing thermodynamics, or execute the plan. Those decisions remain in
the application study, where provenance and uncertainty can be checked against the actual
scientific context.
