# 0001 · Lee tri-optimal catalog input

The catalog exposes the Lee source's `tri_optimal` schedule as a separate recipe. The existing provider fingerprint includes the adapter file's contents, so the new recipe uses its own adapter and the same pinned vendor subset. This preserves the existing recipe records, provider fingerprints and generated circuits. Requests resolved against the expanded catalog include its new snapshot digest. Portable locks continue to verify against the request and snapshot digest they embed.

The simulator originally recognized Clorco as the only authoritative catalog source for the Chromobius coordinate convention. The simulator prerequisite accepts the new declaration for the exact Lee recipe, provider and source revision. It verifies four returned coordinates per detector and checks the fourth coordinate against the declared measurement basis. The existing Clorco checks remain in their original path. See the [Phase 00 evidence](../evidence/phase-00.md).
