# AGENTS.md

Read `README.md` and `CONTRIBUTING.md` for project background, and the `justfile` for commands.

The repo ships two artifacts:

- the `lustre-server` machine charm (`src/`, `tests/`, `terraform/`)
- `lustre-ops` (`lustre-ops/`), a Python package of shared Lustre operations

## Tooling

Use `just` recipes for everything. Don't call `uv`, `pytest`, `ruff`, `pyright` or `charmcraft`
directly. If no recipe does what you need, ask rather than working around it.

## Workflow

1. Make the change, adding or updating unit tests alongside it.
2. Run `just check` and `just unit`. Both must pass.
3. Report which recipes you ran and their result.

## Conventions

- Unit tests use `ops.testing` (`testing.Context` / `testing.State`). Mock with
  `pytest-mock`, patching the name where it is used (`mocker.patch("charm.apt", autospec=True)`).
- Unit status messages are `StrEnum` members in the module that sets them. Add new messages there;
  tests assert against the enum, not string literals.
- Hook handlers end with `raise StopCharm(<status>)` and the `@refresh_check_lustre` decorator
  sets status. Don't set `self.unit.status` at the end of those handlers.
- Add config options to both `charmcraft.yaml` and `LustreConfig` in `config.py`.
- Charm exceptions go in `src/errors.py`; `lustre-ops` exceptions in `lustre_ops/errors.py`.
  Wrap `subprocess`/`apt`/`systemd` failures in these, and catch them in the charm.
- Binaries are called by absolute path via constants in `constants.py`.
- Commits follow Conventional Commits, scoped by component, e.g. `fix(lustre-server): ...`.

## Public interfaces

- Relation, peer, storage and config names in `charmcraft.yaml` are a contract with deployed
  models, `terraform/` and the `filesystem-client` charm. Don't rename them.
- `lustre-ops` is consumed by `filesystem-client` in
  [canonical/filesystem-charms](https://github.com/canonical/filesystem-charms), pinned to a commit
  of this repo. Treat changes to its public functions and exceptions as breaking, and keep it free
  of `ops` and charm-specific code. Bump `version` in `lustre-ops/pyproject.toml` in the same PR
  as any `lustre-ops` change, following semantic versioning.

## Gotchas

- **Data safety.** `lustre_fs.py` runs `zpool create` and `mkfs.lustre`, which destroy data. The
  `_pool_exists` / `_target_exists` guards stop existing targets being reformatted on hook re-runs
  and restarts. Any change to these guards needs unit tests covering the "already exists" path.
- **Uncaught storage `ModelError` in `_on_start` is intentional** (see the FIXME there).
- `lib/charms/filesystem_client/v0/filesystem_info.py` is vendored from `filesystem-client`, and
  `lib/charms/grafana_agent/v0/cos_agent.py` is copied unmodified from the `grafana-agent` charm
  library.
- How lustrefs-exporter is installed (currently a bundled deb, later a snap) is known only to
  `src/exporter.py`. Keep install details out of the charm and `state.py`.
- Integration scenarios live in both `tests/integration/features/*.feature` and
  `tests/integration/plans/lustre.yaml`; keep the two in sync.

## Boundaries

**Always**

- Add tests for new behaviour and error paths.

**Ask first**

- Running `just integration` / `just test`, or `just build`. These need Juju, LXD or charmcraft,
  create VMs and take a long time.
- Changing public interfaces, `lustre-ops` public APIs, or `terraform/` variables.
- Adding or upgrading dependencies (`just upgrade`), or changing the platform/base.
- Changing `.github/workflows/` or the `justfile`.

**Never**

- Edit the vendored `lib/charms/...` library, or hand-edit `uv.lock`.
- Weaken the reformat guards in `lustre_fs.py`, or run `zpool`/`mkfs.lustre`/`lnetctl` on the
  host.
- Commit, push or create branches unless asked.

## Keeping this file current

Treat this file as code. If an agent makes the same mistake twice, or a convention changes,
update `AGENTS.md` in the same PR. Delete instructions that are no longer true, and don't copy in
anything already stated in the `justfile`, `pyproject.toml`, `charmcraft.yaml` or code comments.
Tool-specific files (for example `CLAUDE.md`) should only import this one.
