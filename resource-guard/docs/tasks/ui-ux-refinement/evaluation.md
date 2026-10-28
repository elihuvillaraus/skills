# Independent evaluation — US003 Docker backend

EVALUATOR_APPROVED — US003 backend scope, after the correction recheck below.

Evaluation date: 2026-10-28. This verdict is limited to the operational Docker Python service and real localhost HTTP boundary. It does not certify native appearance, native recovery behavior, installation, or live Docker mutations. No real Docker mutation was attempted. All mutation runners and persistent journals used disposable temporary state.

## Reproducible blocker

The service does not bind the reviewed Docker context identity. A plan created with `docker context show` returning `reviewed-context` is accepted and its start command executes after the same lookup returns `replacement-context`, provided both contexts resolve to the same UNIX endpoint and daemon ID. The resulting operation completes. The formal contract explicitly requires revalidating current endpoint/context and daemon identity before every mutation.

`Session` retains endpoint and daemon but discards the context name; plans retain `_endpoint` and `_daemon` only. `_fresh` therefore cannot detect the changed context. This is a contract mismatch, not evidence that an action crossed to a different daemon: the endpoint and daemon remained identical in this reproduction.

Reproduce from the canonical skill directory:

```sh
cd scripts
python3 -B -m unittest test_docker_evaluator.IndependentPersistence.test_changed_context_alias_blocks_reviewed_effect -v
```

The decisive failure is `A changed context alias reached the mutation runner`. The minimal correction is to bind the discovered context identity in the plan and compare it during fresh validation, including the check after durable step intent. An explicit reconciliation of the contract to endpoint/daemon identity alone would also resolve the specification mismatch, but that decision belongs to the task owner.

## Verified evidence

The focused existing run passed 24 cases: `python3 -B -m unittest test_resource_docker_actions.Safety test_resource_docker_http -v`. It covered full-ID schemas, changed daemon identity, membership changes before execution and during intent persistence, changed StartedAt during intent persistence, blocked durability with responsive operation polling, duplicate execute acceptance, fixed stop grace argv, retained resources, rounded I/O refusal, visibility/reset continuity, detail timeout preservation, unknown timeouts, and consumed-token reload replay.

The independent file `scripts/test_docker_evaluator.py` adds actual persistence inspection and reload checks. It verifies that the journal contains the accepted plan/operation mapping and pending exact step intent before the mutation runner is called; a completed operation reload returns the same operation without another runner call. An injected intent fsync failure causes no mutation, and reloading the last durable journal preserves the same operation as unknown without replay. A changed endpoint introduced immediately after durable intent also prevents the mutation. These checks passed.

The independent real HTTP subprocess check passed missing authentication, a hostile Host header, duplicate Content-Length headers, an empty Transfer-Encoding header, unknown operation fields, and abbreviated container IDs. Existing real HTTP checks passed hostile Origin, duplicate JSON keys, nonfinite JSON constants, oversized bodies, unexpected query parameters, and duplicate IDs. CPU returned while the explicit disk worker was blocked; the disk result remained partial with incomplete coverage. This is real HTTP transport evidence with a fake Docker runner, not a live daemon result.

Source inspection confirms a closed action-to-argv mapping, selected exact IDs, no shell execution, no raw Compose configuration execution, no force flag, and no volume/image/prune deletion command. Retirement conservatively retains networks and reports their names and IDs. Detail and disk unknown measurements remain null. Activity is attached to a copy of visible inventory and rounded formatter I/O cannot establish quiet classification. Durability I/O uses its own serialization lock rather than holding the polling state lock.

The first independent run had five passes and the one context blocker; the additional post-intent endpoint test subsequently passed. Root owns the final integrated Python run and native/live-fixture evaluation. The evaluator did not repeat the full suite or modify implementation source.

## Correction recheck

The context blocker is resolved. The service now stores context name, discovery override mode, and canonical Docker configuration directory alongside endpoint and daemon identity. Fresh validation compares these values before effects, after durable step intent, and during postcondition verification. Unconsumed plans are bound to the originating server session; consumed operation replay remains available after reload.

The independent command `python3 -B -m unittest test_docker_evaluator -v` now passes all nine cases. The original context-change reproduction no longer reaches the mutation runner. An additional independent case changes context only after the mutation: verification refuses success, marks reinspection required, and actual journal reload/replay returns the same failed operation without repeating the effect. Another added case persists an unconsumed plan, reloads the service, and verifies a definite 409 refusal with no runner call. Completed and unresolved operation reload proofs continue to pass.

Three focused owner regressions were independently rerun and passed: `test_execute_refusal_acceptance_is_only_stated_when_proven`, `test_corrupt_journal_does_not_claim_no_prior_acceptance`, and `test_same_endpoint_config_and_override_mode_changes_block_mutation`. Definite refusals expose `accepted:false` only for a known unconsumed plan with a healthy journal. Consumed-token mismatch, missing plans, and corrupt persistence do not claim that no earlier acceptance occurred. Native recovery interpretation remains the separate guardian's responsibility.

No backend blocker remains in the evaluated scope. Native appearance, installed-app behavior, live disposable-container actions, and the final full integrated suite remain outside this approval.

## Final template and inventory-bound amendment

EVALUATOR_APPROVED remains valid for the backend amendments. The selected inspect projection uses safe `index` lookups for optional mount fields and network IDs, preserving a missing bind-mount name as null without exposing raw inspect data. The read-only context enumeration limit is now 256; selected mutation and project retirement targets remain capped at 64. Explicit disk measurement slices to 64 IDs and retains its incomplete-coverage reason alongside subsequent measurement failures. The specification records this separation of metadata scope from mutation scope.

Six narrow regression cases were independently rerun and passed: bind-mount missing-name projection, selected detail with 65 inventoried containers, refusal of 65 project action targets before effects, disk measurement of only 64 out of 65 containers with partial coverage, truncation at 256 inventory records, and the independent 64 dangling-image limit. The mutation command mapping, fresh membership checks, bounded runner output, and deadlines remain in place. No implementation source change or live Docker action was performed by this evaluator; the owner records live-fixture evidence separately.
