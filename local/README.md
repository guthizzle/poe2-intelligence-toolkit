# Local machine paths

Copy `paths.example.json` to `paths.json` (git-ignored) and fill in the paths
on your machine. Tools read it to find the installed Path of Building and your
saved builds. Nothing here is required for agents working in the cloud.

On Windows, Path of Building (PoE2) normally installs to the example's
`pob_install_dir`. If Documents is redirected to OneDrive, builds are in
`C:/Users/<you>/OneDrive/Documents/Path of Building (PoE2)/Builds/`.

`data_dir` is the private folder for your own data (prices, ledgers, builds); `POE2_DATA_DIR` does the same. See
[governance/setup.md](../governance/setup.md). The trade service writes its own `trade_db` here when you install it.
