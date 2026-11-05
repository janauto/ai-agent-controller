# Phase 33 — USB input power, still WIP

The board remains two copper layers, 24 × 94.5 × 1.2 mm. USB_VBUS_RAW and VBUS_FUSED are now connected, including both connector VBUS contacts, F1, U9, D1, C9 and U5. No component placement was changed in this transaction.

- [Saved and reopened source](../snapshots/usb-slot-repair-r3-reopened-readback.json): 334 tracks, 72 vias; native DRC has zero clearance errors and 78 connection records remaining.
- [Connectivity gate](phase33-repaired-full-net-gate.json): 23 required connection groups passed; native and geometric connectivity agree; whole-board release remains false.
- [Complete saved-copper spacing audit](phase33-repaired-complete-spacing.json): passed with the existing rules, including actual pours and three physical slots embedded in footprints.
- [Transaction parity](usb-slot-repair-transaction.json): only five explicitly identified faulty primitives were removed/replaced; other copper and all component poses/nets were preserved.
- Restore: [33-usb-input-power-repaired-WIP.epro2](../checkpoints/33-usb-input-power-repaired-WIP.epro2), 1,133,527 bytes, SHA-256 `06d4ac720fbcbe8d656087117f1fd0f28b9966fc35a53fcc7250f6d497cb6b56`.

## Failure and correction

The first USB power candidate passed an incomplete geometric precheck but native DRC found three track/slot, one via/slot and one drill/slot violation. The missing objects were layer-12 FILL records nested inside the J1 footprint. The checker now transforms and checks these physical cutouts on both copper layers and applies the saved slot/track, slot/via and slot/drill rules. It also rejects unknown net names.

The [known-bad regression](usb-slot-regression-known-bad.json) now rejects all five conflicts. The failed native state is retained in [33-FAILED-usb-locating-slot-conflict.epro2](../checkpoints/33-FAILED-usb-locating-slot-conflict.epro2). The replacement passes both independent geometry and native DRC without relaxed rules.

The right connector VBUS escape is locally 0.25 mm to pass between its neighboring contact and locating hole, then joins wider copper. Its worst-case current and temperature budget still belongs to final electrical review.

Reopening initially timed out because another browser tab owned the document. Screenshot 59 records the actual prompt. The editor's save-and-close-other-document operation recovered ownership; a fresh readback and transaction comparison verified the saved routes. There is no screenshot of the five routing errors before repair; the native failed file and machine-readable report are the evidence for that state.

## Next entry

R5 has been copied from R4 for USB series resistors, a VBUS detector and key harness interfaces; see `snapshots/schematic-r5-copy.json` for returned UUIDs. This is not yet the completed R5 schematic. USB data, control/audio/key nets, daughterboards, final mechanical checks, manufacturing files and final Claude acceptance remain open.
