# Native Trash feasibility

This test operates on one newly created, disposable 45-byte text fixture. It does not authorize real cleanup. No pre-existing Trash contents were inspected or changed, and no permanent purge was performed.

The test invoked Foundation NSFileManager through a constant JXA script executed by /usr/bin/osascript. The fixture path was passed as a separately serialized JSON argument. The native method was trashItemAtURLResultingItemURLError, using Ref output parameters for the resulting URL and error.

Result: FAIL. Exit code: -11.

Original: `/Users/elihuvillaraus/Library/Caches/disk-recovery-feasibility-17ff2a7a-281f-46f8-bea1-43498552945c/native-trash-fixture.txt`.
Original still exists: False.
Before inode/device: 422582641/16777232.

The original fixture path disappeared, but the native process crashed before returning its resulting URL. The Trash destination was therefore not received through the native API. Its empty fixture parent directory remains in Library/Caches. The JSON receipt preserves the exact API result and filesystem evidence.

## Exact expected-path probe

{"path": "/Users/elihuvillaraus/.Trash/native-trash-fixture.txt", "inode": 422582641, "device": 16777232, "size": 45, "matches_created_fixture": true}

This probe does not establish a native resulting-URL receipt and does not change the FAIL result. No second fixture was created.
