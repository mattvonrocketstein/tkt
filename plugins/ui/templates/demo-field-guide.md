> **Demo ticket.** A tour of what a ticket body can hold: nested sections to drag by their grips, tables, lists, code, diagrams and links to other tickets. It is not real work; don't pick it up.

The imaginary kettle app ships its firmware over the air. This ticket plans the update flow, and its subtasks draw the diagrams: {{pikchr}} and {{state}}.

## Goals

- An update never leaves the kettle unable to boil.
- A failed update rolls back on its own.
- The user sees progress, and can put it off until later.

## Design

### Flow

```mermaid
flowchart LR
  idle --> check{update?}
  check -- no --> idle
  check -- yes --> download --> verify
  verify -- bad --> idle
  verify -- good --> flash --> reboot --> idle
```

### Partitions

| Slot | Holds | Size | Written by |
| :--- | :--- | ---: | :---: |
| A | running firmware | 512 KiB | flash |
| B | the next firmware | 512 KiB | download |
| boot | which slot to boot | 4 KiB | verify |

#### Rollback

1. Boot slot B with a trial flag.
2. If the heater self-test passes, clear the flag.
3. Otherwise reboot into slot A:
   - the trial flag is still set,
   - so the bootloader picks A,
   - and reports the failed version on the next check.

#### Checksums

```python
import hashlib


def verify(image: bytes, expected: str) -> bool:
    return hashlib.sha256(image).hexdigest() == expected
```

### Settings

The update setting goes on the settings page from {{kettle}}:

```json
{"updates": "auto", "window": "02:00-04:00", "channel": "stable"}
```

## Plan

- [x] Agree on two slots, not one
- [x] Pick sha256 for checksums
- [ ] Draw the update states
- [ ] Write the rollback test

## Changes

```diff
-boot_slot = A
+boot_slot = A if trial_failed else B
```

## Notes

> Keep a slot you know boots. Everything else is detail.

Press <kbd>Ctrl</kbd>+<kbd>Enter</kbd> in an editor to save. The checksum choice follows the vendor's advice.[^vendor]

[^vendor]: An imaginary vendor, like the kettle.
