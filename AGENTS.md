# dotfiles

Personal configs and CLI tools for Fedora, Debian/Ubuntu and macOS. The repo
is mirrored publicly: keep secrets, host names and per-machine settings in the
machine-local files below.

## How files take effect

- `home/` mirrors `~`, and each file is symlinked to the same path below `~`.
  Saving a file under `home/` changes the live config of this machine at once.
- Edit the file under `home/`, not its path in `~`. `sed -i` on the link
  replaces it with a detached copy.
- After editing `home/.zshrc`, run `zsh -n home/.zshrc`. A syntax error there
  breaks every new shell.
- `install.py` creates the links. `update.sh` runs it, links `~/.tmux.conf` to
  `home/.tmux.conf_v2` and writes missing machine-local files. Both change the
  live home directory, so run them only when the user asks.
- `install.py` links every file on disk under `home/`, tracked or not. Fonts
  and desktop files depend on `~/.config/dotfiles/compilenix/config.yml`. The
  desktop files are two hard-coded path lists in `install.py`: add a new
  desktop-only file there, or servers get it too.
- It silently skips a target that already exists, so a plain file in `~` keeps
  winning over the repo. Check with `readlink -f ~/<path>`.
- It leaves a dangling link in `~` when you delete or rename a file here.
  Remove that link by hand. For other machines, add a cleanup to the "remove
  old stuff" part of `update.sh`.
- Known bug on Python 3.13 and later: it creates an empty directory for each
  file it skips, for example `~/.tmux.conf_v1/`.

## Machine-local files, not in git

- zsh: `~/.zshrc.env` (feature switches, read first), `~/.zshrc_include` and
  `~/.zshrc.d/*.sh` (read after the aliases and functions, so they override).
- Others: `~/.gitconfig_include`, `~/.vimrc_include`, `~/.tmux.conf_include`,
  `~/.alacritty_include.toml`, `~/.zlogout_include`, `~/.ssh/config`.
- `home/.gitconfig` includes its file first, so its own values win.
- `update.sh` holds the default contents and writes them only if the file is
  missing. Changing a default does not reach existing machines.

## Hazard: update-dotfiles

The zsh functions `update-dotfiles` and `update-dotfiles-non-interactive` run
`git reset --hard` in `~/dotfiles`, then pull and run `update.sh`. That
destroys all uncommitted edits, including the user's. Only the first one asks.
A new interactive zsh offers the same update when `origin` is ahead: answer No.

## Add a CLI tool

1. Create `home/dotfiles_bin/<tool>` with a shebang such as
   `#!/usr/bin/env python3`, support `--help`, and `chmod +x` it.
2. Desktop-only tool: add it to the `dotfiles_bin` entries in `install.py`.
3. Link it: `ln -s ~/dotfiles/home/dotfiles_bin/<tool> ~/dotfiles_bin/<tool>`.
   `home/.zshrc` puts `~/dotfiles_bin` on PATH, but only in interactive shells
   with `TERM` other than `dumb`. Elsewhere, call it by its full path.
4. Add tests as `test/test_<tool>.py`. Copy the loader at the top of
   `test/test_jsonalign.py`, which imports a tool without a `.py` suffix.
5. Done when `~/dotfiles_bin/<tool> --help` works and the tests pass.

## Test

- Run from the repo root: `python3 -B -m unittest discover -s test`.
- `-B` prevents `test/__pycache__`, which `.gitignore` does not cover. Keep
  `sys.dont_write_bytecode = True` above the loader too: bytecode in
  `home/dotfiles_bin/` would get linked into `~`.
- To test the installer, follow "Test / Build / Dev" in `README.md`, but in a
  copy of the repo. It edits `home/.zshrc` and mounts the repo into a container.

## Commit

- Commit directly to `main`, without feature branches or merge requests.
- Subject: `<scope>: <message>`, for example `zsh: add function set-shell-title`
  or `dotfiles_bin: add jsonalign JSON formatter`.
- Run `git status` first and stage only your own changes, by path. The tree
  often holds the user's edits, and btop and htop rewrite their own configs.
- A push reaches every other machine: its next zsh offers the update.
