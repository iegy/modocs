# Known issues
- No editor or installer exists yet (see PROJECT-STATUS).
- CI results cannot be read from the authoring session (GitHub API paths for Actions/Pages are blocked by its proxy).

R07.1: native client acceptance remains open after the owner's Portable freeze. Text search/copy from PDFs depends on the embedded text mapping; the synthetic Arabic subset-font fixture returned incorrect text despite rendering glyphs. Recovery cannot restore changes made after the last successful checkpoint. See docs/relay/R07.1-STABILIZATION.md for verified scope and outstanding checks.
