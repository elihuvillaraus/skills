# Judge A: correctness and completeness

Verdict: APPROVED for implementation. No concrete fatal blocker was found in the reviewed contract. This approval authorizes no real filesystem mutation and does not certify an implementation that does not yet exist.

Reviewed the complete PRD.md, spec.md, layout.txt, review.html and research.md in this directory. The review covers the design and technical contract, not a measured disk history or verified eligibility of the inventoried worktrees.

The contract distinguishes registration from existing paths and from removal eligibility. It requires real Git evidence for tracked, untracked and ignored changes, locks, detached HEADs, remote-tracking containment, upstream divergence and active process directories. Unknown Git or process evidence blocks removal. Main and shared repositories remain protected, and Git refusal cannot fall back to force, prune or direct directory removal.

Recovery is constrained to server-issued identities, fresh evidence, exact action scope, single-use expiring plans and separate confirmations. It requires symlink and parent-chain checks, receipt-bound Trash purging, per-target results, persistence across restart and actual before/after volume observations. Same-volume Trash and APFS allocation estimates do not promise recovered capacity. The destructive fixtures explicitly cover identity replacement and stale evidence.

Observation remains bounded and asynchronous, reports missing roots and incomplete coverage, distinguishes apparent from allocated bytes, avoids nested-selection estimates and invented historical samples, and keeps the CPU path independent. The UI contract requires full pagination, exact-path review, freshness, reasons for blocked targets and unsupported rows. The HTML is explicitly a review scaffold with no live measurements or executable recovery, which is consistent with its stated role.

Implementation approval remains conditional on the documented external proof gates: disposable native Trash fixtures, real temporary Git repositories, HTTP and filesystem tests, persistence reloads, native tests and captures, evaluator and guardian-angel. An unavailable activity query or unproven native bridge must leave the affected action disabled. Capacity constraints do not convert a skipped build into a passing validation.

The five exact .next paths awaiting user approval are not authorized by these artifacts. Their approval must not be generalized to whole worktrees, other generated directories, permanent Trash purging or Docker cleanup.

JUDGE_A_DONE

## Narrow final SDD review: purge_generated addendum

Verdict: APPROVED WITH REQUIRED FIXES for the new operation's specification. This is a narrow review of the PRD and spec addenda; it does not reopen the full feature review. The earlier five-path pending-approval statement above is superseded by the parent session's evidence of explicit irreversible approval for exactly five presented .next directories and one exact simulator log. No cleanup has been executed by this review.

The new operation has the correct consent boundary: a fourth closed operation, exact server-issued generated IDs, direct permanent deletion disclosed separately from default Trash, initially unchecked acknowledgment, strict boolean transport validation, operation-specific nonce and fresh per-target safety checks. Recorded approval can apply only to those exact six selections and cannot become a standing preference or authorize another path. TCC denial does not trigger a fallback or broader permission request. The durable per-root intent/outcome protocol, refusal on uncertain evidence and no automatic restart continuation remain in force.

Two small contract fixes are required before implementation enables this operation:

1. Explicitly make any nested .git directory or .git file inside the selected generated tree a blocking eligibility condition for both generated cleanup operations, and add a real fixture proving the nested repository and its unique content survive refusal. The general protected-name statement in spec.md does not say clearly that protection invalidates the containing generated target. Fresh ls-files from the owning checkout cannot find an ignored embedded repository's files, so that check alone can permit permanent loss of independent Git data. This is an inherited protected-data guard, not a new cleanup category or feature.
2. In the HTTP plans contract, replace “For purge, object_ids are receipt IDs” with “For purge_receipts only, object_ids are receipt IDs”; state that purge_generated uses generated-object IDs from the current scan. The new enum makes the existing sentence ambiguous and can cause an incompatible or unsafe handler implementation.

The owning-project activity guard, tracked-content guard and child-symlink semantics otherwise pass this narrow review. Final enabling still requires the specified evaluator, guardian, real filesystem/Git fixtures and exact approval record. A spec approval is not evidence that those implementation gates pass.

JUDGE_A_DONE

### Narrow correction verification

APPROVED. The final Direct-origin addendum gate clarification and matching PRD tail now block the entire generated target on any descendant .git entry, including directory, file and symlink, before planning and execution; real ignored nested-repository preservation fixtures cover both actions. The HTTP plans line and addendum now distinguish receipt inventory/receipt IDs for purge_receipts from current scan/generated IDs for purge_generated. Both required specification corrections are satisfied. Implementation and exact-selection execution gates remain unchanged.

JUDGE_A_DONE
