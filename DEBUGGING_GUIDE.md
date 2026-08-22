# Debugging Guide

## Stuck model lock

`ModelQueueManager`'s Redis lock (`evalon:model:lock`) carries a holder token and a 600s TTL. If inference hangs and the lock never releases, run:

```
make model-unlock
```

This deletes the Redis lock key directly. See `docs/planning/02-ARCHITECTURE.md` §3.

Further entries added as later phases surface real failure modes.
