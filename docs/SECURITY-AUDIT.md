# Security notes

This is the project's own review of 25 December 2026, not an independent audit.

| Risk | Handling | Checked by |
| --- | --- | --- |
| Macros, external links and active content in Office files | Refused before the engine opens them | shell suite |
| Archives that write outside their folder, carry links, duplicate names or expand without limit | Listed and refused before extraction, checked again after | `Archives` tests |
| Files from the internet or a phone | Windows' downloaded-file note is kept on extracted files and set on files received by Mo Drop | Windows-only test |
| XML entities | No entity or network resolution | tool tests |
| Vault | Argon2id (64 MiB, 3 passes), AES-256-GCM in numbered blocks bound to the file, separate recovery key | `VaultAndVersions` tests |
| Mo Drop | TLS 1.2 or newer, one-time code, five attempts, explicit approval, address-bound cookie, origin check, size limits, SHA-256 | `Drop` tests |
| Redaction | The page is rebuilt from pixels and its text is checked for the removed words | `Protection` tests |
| Changed program files | Controllers and tools are checked against digest lists before use. This finds damage, not an attacker who can write to the folder. | start-up |
| TMO Studio | Only installed files load; every other address, permission and new window is refused | native smoke |

Damaged and random inputs were tried against the tools on 25 December; they are refused with a message. Pillow stays at the pinned version. CVE-2026-137940 concerns `ImageMath`, which MoDocs does not use.

Open: independent review and code signing.
