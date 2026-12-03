# ACN-SPEC-002 candidate contract

Protected source revisions: primary a04bf4c54756e791a0195c2aec38b0c7b3fe87ef; clone b600ae8a3340a74b36fc9481e6721c6ddfaad9e0. Successor baseline ce67ac377ee91a98d42a6911df946b09facef1bb. A1 candidate-only public writes; B1 procedural preparation, verified technical enforcement before promotion. No deployment or provider testing.

## Capability and data mapping

Both predecessors parse whitespace-separated code/PIN pairs, generate entries, copy pairs, open the loadcard page, maintain processed history keyed by code, and distribute a bookmarklet. Primary adds raw/generated restoration and clearing. The separate bonus helper performs automated button activation, terms acceptance, email persistence and clipboard reading; these are excluded under S5/S7. Provider URL and field placeholder selectors derive from predecessor source; native/provider compatibility remains unverified. The bookmarklet uses a deliberate prompt, exact origin/path, unique usable inputs, no synthetic provider events, no submission; if values do not bind, manual paste is required. No automated provider or bonus operations.

Retained: batch generation, manual copy/navigation, manual status, clearing, version, bookmarklet code installation, generated history and explicit backup/import. Corrected: copying no longer marks processed, raw and generated usable credentials never persist, anonymous record history cannot be matched to card codes after reload. No credential-derived hash or partial identifier is persisted. This intentionally limits cross-session duplicate matching; re-entry creates new anonymous records unless duplicates are present in the same transient queue. No real card fixtures.

Legacy keys: anycard.rawData.v1 (plain whitespace text); anycard.generatedCards.v1 (array of {code,pin}, optionally JSON-encoded); anycard.processedCards.v1 (map code -> {processedAt}, optionally JSON-encoded). Both support processed map; primary supports all three. Import only from explicitly chosen JSON file: envelope of exact keys, generated array, or processed map. Reject unknown/invalid fields, conflicts and oversized inputs. Duplicate code/pin entries collapse within a file; same code/different PIN rejects the entire file; processed-only entries map to processed status; timestamps must be canonical ISO. Credential-bearing input discarded after preview construction; no legacy values enter persistent state. A repeated legacy conversion creates independent random IDs; warn before append. No automatic access to predecessor storage or migration in production.

Next key: anycard-next.workspace.v1, schema=1, records array (max 1000). Each record exactly {id: random UUIDv4, createdAt: canonical UTC ISO, status: pending|processed, processedAt: null or canonical UTC ISO}. Status is user assertion. Full schema validation for every write/restore. No free text, identifiers derived from credentials, email, tokens, PIN or code. Session queue maps random IDs to pairs, cleared on pagehide/reload/clear. Clipboard remains outside app control; memory clearing is not secure erasure; browser/OS extensions and same-origin code are outside protection boundary. Use dedicated origin, no shared storage/sync.

Writes: Web Locks exclusive lock, exact prior raw comparison, one localStorage setItem, readback, then update committed UI state. Denied/failed writes preserve last verified state; unverified/conflicting state requires reload. Corruption is not silently overwritten. Explicit valid backup replacement permits recovery after corruption; no raw corrupted export. Lack of Web Locks prevents writes. These controls coordinate compliant tabs, not arbitrary malicious same-origin scripts. File input preview is bounded and does not change storage; append uses exact record identity and rejects conflicts, replace requires confirmation. Export validates canonical allowlist. Code rollback never reverses data; retain an independently saved verified metadata backup before replacement. Recovery: reload, preview a known-good backup, explicitly replace; if no valid backup exists, stop rather than claim recovery. Clearing all valid history is explicit and irreversible without backup.

## P4/R6 provisional evidence (pre-validation)

Library pin a244c5763ac3f38ca8a2c2f92a13405e15481694. Reviewed actual source:
- recipe.local-first recipes/local-first.md: reference, local state/import/recovery pattern.
- storage.local-json components/storage.js: reference only; simple unverified writes insufficient; local src/storage.mjs adds locking and readback.
- design.m3-foundation design/m3.css: adapted semantic palette and layout ideas in styles.css; local responsive/touch targets.
- ui.dom-primitives components/ui.js: adapted safe text node/button pattern in src/app.mjs, omitted unrelated formatters/dialogs.
- toolkit.validation tools/toolkit.py: reference only; local preflight, Node tests and Python Chromium runner avoid Decathlon profile/package coupling.
- diagnostics.foundation: deferred.
Current maintained CI and dependency reference 254252e017ea9743425ccbcbb08d1d4f1308ba53: adapted restricted workflow and pinned requirements, full supported Chromium installation. No container adoption. No measured savings. Record actual run identity and result at authoritative checkpoint after validation; no test pass implied by source.

G1–G11 evidence pending actual execution. G12 native acceptance, technical release enforcement, production origin and explicit release authority separate. No main promotion.
