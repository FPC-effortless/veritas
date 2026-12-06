# Reproducing and continuing the research

Start with [the catalogue](catalog.json) and [the landing page](README.md). This guide provides source and evidence navigation. It does not dispatch training, reopen a finished campaign, certify a result or reveal protected evaluation material.

## 1. Resolve the exact work

Read the newest relevant lab and council entries and the source PR. Identify the experiment ID, owner, terminal or live run IDs, current branch, frozen source commit, resource allocation and lease. An open PR is not proof that a worker is running; an old completed run does not authorize another fit. Do not restart work while the prior lease or terminal status is unresolved.

Distinguish these identities:

| Identity | Use |
| --- | --- |
| Canonical role ID | The department's definition and remit. It is not an authenticated worker. |
| Experiment ID | The frozen question and protocol. |
| Source commit | The code actually used by a specific attempt. |
| Run and attempt IDs | The actual execution and any retry; preserve both. |
| Artifact identity | Immutable remote revision/path plus exact byte size and SHA-256. A filename alone is insufficient. |
| Review identity | The separately produced review bound to the exact source/evidence it assessed. |

The catalogue's canonical falsifiers are historical programme definitions. Its `current_assignment` fields are intentionally unresolved until the live queues have been reconciled. Do not turn a null field into a guessed owner or a fabricated pending job.

## 2. Obtain pinned public source

Read the source repository's own `AGENTS.md` and relevant experiment README before running code. The catalogue records checked PR heads separately from their moving branch names. A detached checkout is useful for inspection and replay; use a new isolated branch for authorized repairs.

For example, these commands obtain the checked REPAIR-009 source for inspection only:

```bash
git clone --filter=blob:none --no-checkout https://github.com/FPC-effortless/cdl-attention-experiment.git cdl-attention-experiment
git -C cdl-attention-experiment fetch origin research/cog-math-repair-009-cpu
git -C cdl-attention-experiment checkout --detach 99a97c1b2ff9c669f4e45356b02083d3bc29a621
git -C cdl-attention-experiment rev-parse HEAD
git -C cdl-attention-experiment ls-tree -r --name-only HEAD -- research/math-repair-009
```

Expected `HEAD`: `99a97c1b2ff9c669f4e45356b02083d3bc29a621`. These commands do not train a model. A later branch head may exist; do not silently substitute it for the historical source pin. The original experiment's replay instructions and evidence determine which revision is appropriate.

For the other source records, use their `repository`, `branch` and `head_commit` values in `catalog.json`. A PR's historical body links may point to an older source revision; preserve that distinction.

## 3. Establish the inputs before execution

A meaningful replay needs the following actual records. If one is missing, record the gap rather than reconstructing it from a title or summary.

- Frozen objective, hypothesis, baseline, smallest decisive test, acceptance and falsification criteria.
- Source commit, exact configuration, environment lock and relevant native/kernel versions.
- Dataset revision, permitted use, split manifest and digests; preserve training/development/protected-evaluation separation.
- Model size, seeds, training duration and exposure, optimizer state and matched-resource accounting appropriate to the claim.
- Execution receipts, complete outputs and failures, checkpoint identity where applicable, observed duration and cost.
- Original replay commands, declared numerical tolerances and independent review requirements.

A report, source-only proof, diagnostic replay, component fit, continuation and new terminal training fit are different evidence categories. Only eligible new terminal fits with real receipts increment a new-fit count. Keep campaign-reported totals separate from independently verified totals.

Necessary Kaggle/MoLabs GPU use is authorized by the user, subject to these existing experimental and access requirements. Do not infer quota, a current accelerator reservation, private custody or an active worker from that authorization.

## 4. Verify archived bytes without changing their meaning

Use the proper authorized source/destination. Retain the original export identity, name, size and SHA-256 before transfer. Never overwrite an earlier canonical archive. Retrieve the saved object in a separate fresh directory and compare the archive bytes, CRC, complete member inventory and member hashes with the frozen original.

An upload receipt, link that opens, Git tree, archival digest or green CI result alone does not close custody or prove scientific acceptance. Avoid executing archived scripts or deserializing model objects merely to verify their byte identity. Protected rows and hidden labels remain within their authorized boundary.

This handoff reports **137 recovered original archives in verified owner-only private GitHub custody out of 152 supplied references**, with **15 original-content gaps**. The [public custody closeout](https://github.com/FPC-effortless/veritas/issues/597#issuecomment-7454610617) records fresh retrieval and integrity verification for that recovered collection. The whole lab archive population remains incomplete, other owners' custody obligations remain open, and this status does not claim that all linked historical public evidence has been freshly verified.

## 5. Record the replay or repair append-only

`catalog.json` includes an `experiment_record_template` with null fields. It is a blank template, not a recorded experiment. Fill it only from real evidence and save it under the established convention in the source or authorized evidence repository. Use a new record ID for a changed protocol or revised conclusion; link the superseded record without deleting it.

The record must bind the exact source, data/split rights and digests, seed/config/environment, outputs and failed attempts, checkpoint receipts, measured resources, replay instructions, limitations, independent review and next owner. Check that every remote reference resolves for the intended audience. Public records contain only the fields permitted by the disclosure hold; private records retain the exact restricted identities needed for recovery.

Keep states explicit: proposed, queued, running, terminal, restored, independently reviewed and scientifically accepted are separate. An owner-operated session or navigation helper is not an independently authenticated department head submission.

## 6. Check this catalogue locally

From a checkout of the Veritas branch containing these documents, the following metadata-only check compares all 18 canonical records with the pinned programme and validates the selected source identities. It does not invoke the Research Lab CLI or any experiment.

```bash
python3 - <<'PY_CHECK'
import json
import re
import subprocess
from pathlib import Path

catalog = json.loads(Path('docs/research/catalog.json').read_text())
base = catalog['veritas_base_commit']
path = 'integrations/research_lab/examples/frontier_unified_program.json'
canonical = json.loads(subprocess.check_output(['git', 'show', f'{base}:{path}']))
roles = catalog['roles']
assert len(roles) == 18
assert len({role['id'] for role in roles}) == 18
assert [role['canonical_definition'] for role in roles] == canonical['lanes']
assert catalog['provenance']['canonical_roster_blob_sha'] == subprocess.check_output(
    ['git', 'rev-parse', f'{base}:{path}'], text=True
).strip()
source_ids = {source['id'] for source in catalog['source_records']}
assert len(source_ids) == len(catalog['source_records'])
for source in catalog['source_records']:
    assert re.fullmatch(r'[0-9a-f]{40}', source['head_commit'])
    assert source['pr_url'].startswith('https://github.com/' + source['repository'] + '/pull/')
    assert source['source_tree_url'].endswith('/tree/' + source['head_commit'])
for role in roles:
    assert set(role['verified_role_specific_source_record_ids']) <= source_ids
    assert role['current_assignment']['status'] == 'NOT_RECONCILED_BY_THIS_NAVIGATION_HANDOFF'
    assert role['current_assignment']['run_id'] is None
assert catalog['experiment_record_template']['is_template'] is True
assert catalog['experiment_record_template']['record_id'] is None
print('Catalogue metadata checks passed; no experiment was run.')
PY_CHECK
```

This check tests catalogue consistency. Remote access, fresh source/evidence readback, actual execution and independent scientific acceptance need their own receipts.

## 7. Continue through the existing owners and gates

Use [#482](https://github.com/FPC-effortless/veritas/issues/482) for execution ownership and durable run reconciliation, [#495](https://github.com/FPC-effortless/veritas/issues/495) for cross-department requests and review, and [#597](https://github.com/FPC-effortless/veritas/issues/597) for migration status. Preserve [#493](https://github.com/FPC-effortless/veritas/issues/493), the hourly schedule, protected evaluation, source rights and independent acceptance.

For changes in Veritas, follow [repository instructions](../../AGENTS.md), [branch policy](../agents/branches.md) and [review provenance](../automation/review-provenance.md). Keep this documentation handoff on its isolated branch until the appropriate integration action is authorized. All Veritas PRs trigger CI; do not assume a documentation PR produces no public artifacts.
