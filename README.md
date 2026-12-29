# ppm catalog

The applications [ppm](https://github.com/AzmainMahatab/ppm) offers. Each has one file in
[`apps/`](apps), named after its id. ppm downloads the list by itself when a folder is set up, when
applications are installed or updated and when it checks for updates, so a change here reaches
everyone without a new ppm.

## Add or change an application

1. Add or edit `apps/<id>.json`. Copy a similar application to start from; Visual Studio Code
   checks the file as you type. What each field means is in ppm's
   [specification](https://github.com/AzmainMahatab/ppm/blob/main/SPEC.md#2-manifest-contract).
2. Try it: put the entry under `"apps"` in the `.ppm/apps.json` of a ppm folder, then run
   `ppm install <id>` and `ppm run <id>`. Your own entry counts before the catalog's.
3. Open a pull request. Every changed application is then installed and run on x64 and ARM64. It has
   to open a window and carry ppm's engine. A console application opens none: give
   `tests/console-commands.json` a command for it that ends by itself.

After the merge the same checks run again, and the list is signed and published as this
repository's latest release.

### Rules

* **Only the publisher's own download**, over HTTPS. Whoever controls it decides what runs on
  people's computers.
* **An update replaces the application's folder**, so its settings must be in the user profile.
  Portable editions often save beside the program; removing their marker file with
  `post_install.remove_files` usually turns that off.
* **`target_dir` and `executable` never change.** ppm finds an installed application by them. A
  runtime that other applications use has no `executable`; ppm finds it by its folder.
* **An entry that uses something new in ppm says so** with `"requires_ppm": "0.4.0"`. Older
  versions then show that application as needing that version, and the rest of the list as always.
* **`provides` names what the application is mainly for**, not everything it can open. Of two applications
  that offer the same, the first by id answers: with `.pdf` in Firefox's entry, SumatraPDF would never
  get one.
* **Links an application registers by itself need no entry**: VS Code does so with `vscode:` when it
  starts. Only one that its installer would register, as with Zoom, has to be named.
* **To withdraw an application, delete its file.** Who has it can still open and uninstall it, but
  no longer install or update it.

## How a catalog is trusted

The published `catalog-v1.json` holds the list as text and a
[minisign](https://jedisct1.github.io/minisign/) signature over it. ppm refuses a list that is not
signed with a key it knows, or that is older than the one it has. To check it yourself:

```bash
gh release download --repo AzmainMahatab/ppm-catalog --pattern catalog-v1.json
jq -j .catalog catalog-v1.json > catalog.json
jq -j .signature catalog-v1.json > catalog.json.minisig
minisign -V -p catalog.pub -m catalog.json
```

### For the maintainer

* The signing key is the secret `CATALOG_SIGNING_KEY` of the `publish` environment, which only the
  `main` branch can use. ppm also accepts a second, reserve key that is kept offline.
* **If the signing key is lost or stolen**: put the reserve key into the secret and its public half
  into `catalog.pub`, then publish. Every ppm in use accepts it. Release a ppm that no longer trusts
  the old key and has a new reserve.
* **A change that existing versions cannot read at all** gets a new file name (`catalog-v2.json`)
  beside this one. A new field in some entries needs only `requires_ppm`.
* Every Monday all applications are run again, because a publisher's new release can break an entry
  nobody touched. GitHub reports a failure by e-mail.
