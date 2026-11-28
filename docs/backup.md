# Encrypted backup (optional)

Nothing leaves this computer unless you set this up. `fitlib sync` keeps an encrypted copy of
the library in a folder you choose, typically on a USB drive or NAS; a cloud-synced folder
(such as iCloud Drive) works too. Everything is encrypted on this computer before it is
written there; reading, search and analysis stay local.

```bash
fitlib sync setup /Volumes/Backup/fitlib    # asks for a passphrase
fitlib sync push                            # uploads what changed
fitlib sync status                          # the latest copy, and what a push would upload
fitlib sync passphrase                      # change the passphrase

# On another computer, with `library` in its config pointing at an empty folder:
fitlib sync restore /Volumes/Backup/fitlib
```

## How it works

- **Keys.** Each library has a random 256-bit key, kept in the macOS Keychain. The sync
  folder's `keyfile` holds a copy encrypted with your passphrase (Argon2id, 64 MiB), so a new
  computer needs only the folder and the passphrase. fitlib can't recover the passphrase: if
  you lose it and every computer's Keychain copy, the sync folder can't be read.
- **What the folder shows.** `keyfile`, `manifest` and files named `objects/<2 hex>/<64 hex>`.
  Names are keyed hashes, so they don't reveal dates, ride ids or file hashes. Each object is
  AES-256-GCM encrypted and bound to its place in the library, so objects can't be swapped or
  edited without restore noticing. Original files and the catalog are compressed first. Sizes
  are not hidden.
- **What's copied.** Original files, streams and a snapshot of the catalog (rides, your notes,
  tags, bikes, athlete history, settings). Watched folders and sync settings belong to this
  computer and stay behind.
- **Pushing.** Only changed files are uploaded. Writing the manifest is the last step, so an
  interrupted push leaves the previous copy whole; objects no longer needed are removed after
  it. One computer pushes at a time: if another pushed since this library last pushed or
  restored, `push` stops and `--force` replaces that copy.
- **Restoring** only writes into an empty library, checks every object against the manifest,
  and writes the catalog last, so an interrupted restore can be run again. A copy from a newer
  fitlib is refused.

The same encrypted format is the groundwork for a possible web version later.
