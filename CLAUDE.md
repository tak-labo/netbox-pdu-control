# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Lint
make lint                  # uvx ruff check only
make ci                    # lint + Docker integration tests (mirrors CI)

# Integration tests (requires netbox-docker running at ../netbox-docker)
DC="docker compose -f ../netbox-docker/docker-compose.yml -f ../netbox-docker/docker-compose.override.yml"
$DC exec netbox python manage.py test netbox_pdu_control.tests -v 2

# Run a single test class
$DC exec netbox python manage.py test netbox_pdu_control.tests.test_models.ManagedPDUModelTest -v 2

# Unit tests only (no NetBox/DB required)
uvx pytest netbox_pdu_control/tests/test_backends_raritan.py
uvx pytest netbox_pdu_control/tests/test_backends_unifi.py

# After code changes
# NOTE: The plugin is baked into the image (not volume-mounted).
# Changed files must be copied into the running container before restarting.
SITE_PKG=/opt/netbox/venv/lib/python3.12/site-packages/netbox_pdu_control
for f in forms.py views.py models.py filtersets.py; do
  docker compose -f ../netbox-docker/docker-compose.yml -f ../netbox-docker/docker-compose.override.yml \
    cp netbox_pdu_control/$f netbox:$SITE_PKG/$f
done
$DC exec netbox python manage.py migrate
$DC restart netbox netbox-worker

# To rebuild the image permanently (required after docker compose down -v)
docker compose -f ../netbox-docker/docker-compose.yml -f ../netbox-docker/docker-compose.override.yml build

# Generate migrations (model changes)
$DC exec -e DEVELOPER=True netbox python manage.py makemigrations netbox_pdu_control
```

## Architecture

This is a NetBox plugin. NetBox is a Django application — all NetBox base classes, generics, and utilities must be used (not raw Django equivalents).

### Models (`models.py`)

Four models, all inheriting from `NetBoxModel` (except `PDUNetworkInterface` which uses plain `models.Model`):

- **`ManagedPDU`** — 1:1 with NetBox `Device`. Stores API credentials and sync metadata. The central object.
- **`PDUOutlet`** — Per-outlet power readings and status. FK to `ManagedPDU`, optional FK to `Device` (connected device).
- **`PDUInlet`** — Per-inlet power readings (whole-PDU metrics). FK to `ManagedPDU`.
- **`PDUNetworkInterface`** — NIC info for a PDU. Replaced entirely on each sync.

### Vendor Backend System (`backends/`)

The key abstraction. `BasePDUClient` defines the interface; each vendor implements it:

```
backends/
  base.py       # BasePDUClient (ABC) + PDUClientError
  raritan.py    # RaritanPDUClient — JSON-RPC 2.0 over HTTPS
  unifi.py      # UniFiPDUClient  — REST API with session or API key auth
  __init__.py   # get_pdu_client(managed_pdu) — factory function
```

`get_pdu_client()` selects the backend by `managed_pdu.vendor` key. Views and sync logic call only `BasePDUClient` methods — no vendor-specific code outside `backends/`.

To add a vendor: implement `BasePDUClient` → register in `_VENDOR_BACKENDS` → add to `VendorChoices` → migrate.

### Credentials (`credentials.py`)

`get_pdu_client(managed_pdu, request=None)` resolves credentials via `credentials.get_credential()`, mirroring the pattern in `netbox-bmc`:

1. **netbox-secrets** (if installed) — `Secret` with role `pdu-credentials` assigned to the Device. `Secret.name` = username, `Secret.plaintext` = password. Decrypted via the request's session key (web views) or a service account's private key (background/system jobs, `request=None`).
2. **Plaintext fallback** — `ManagedPDU.api_username`/`api_password`, used when netbox-secrets is unavailable, has no matching secret, or decryption fails.

All django/netbox-secrets imports in `credentials.py` are function-local (not module-level), so `backends/__init__.py` stays importable in isolated unit tests that run without Django installed (`test_backends_raritan.py`, `test_backends_unifi.py`, `test_factory.py`, `test_credentials.py`). Do not move these imports to module scope.

Every view that calls `get_pdu_client()` must pass `request=request`; system jobs and RQ jobs call it with no `request` (service account path).

### Views (`views.py`)

Uses NetBox generics (`netbox.views.generic`) and `@register_model_view`. Key non-CRUD views:

- `ManagedPDUSyncView` — calls `get_pdu_client()`, updates all outlets/inlets/network interfaces, sets `sync_status`/`last_synced`
- `PDUOutletPowerView` — sends power commands (on/off/cycle); cycle enqueues `jobs.update_outlet_status` via `django_rq`
- `PDUOutletPushNameView`, `PDUInletPushNameView` — write names back to PDU; also update `PowerOutlet.label`/`PowerPort.label` on connected NetBox device

### Background Jobs (`jobs.py`)

Single function `update_outlet_status()` — run via RQ after power cycle to refresh outlet state from PDU. Enqueued with `django_rq.enqueue()` in views.

### REST API (`api/`)

Standard NetBox DRF pattern. **`api_password` is intentionally excluded from `ManagedPDUSerializer`** — do not add it.

### GraphQL (`graphql/`)

Strawberry/strawberry-django. Covers all three main models. `enums.py` mirrors `choices.py` for GraphQL consumers. **`api_password` is intentionally excluded from `ManagedPDUType`** — never switch that type to `fields="__all__"`, which silently overrides `exclude`.

## Key Conventions

- **Comments and docstrings**: English only
- **Commit messages**: English, one line
- **Line length**: 120 characters (ruff)
- **`isinstance` calls**: use `X | Y` syntax, not `(X, Y)` tuple (UP038)
- **Exception re-raises**: always `raise ... from e` in except blocks (B904)
- **`api_password`** is stored as plaintext — never expose it in API responses or logs
- **`PDUNetworkInterface`** is replaced entirely (delete + recreate) on each sync, not updated in place
- **`ManagedPDUSyncView`** wraps all DB writes in `transaction.atomic()`; on failure only `sync_status` is saved via `update_fields=['sync_status']`
- **pre-push hook**: `uvx pre-commit install --hook-type pre-push` (runs lint + Docker tests before every push)
- **UniFi power cycle**: contains `time.sleep(3)` — known blocking limitation, do not remove
- **Releases**: every PR that ships in a release must add a `CHANGELOG.md` entry (see `CONTRIBUTING.md` § Deploying)

## Testing

- **Integration tests** (`tests/test_models.py`, `test_api.py`, `test_views.py`, `test_graphql.py`): require running netbox-docker. Use `manage.py test`.
- **Unit tests** (`tests/test_backends_raritan.py`, `tests/test_backends_unifi.py`): mock HTTP, no DB needed. Use `uvx pytest`.
- View POST tests use superuser (`is_superuser=True`) to bypass NetBox `ObjectPermission` system.
- Power control and push-name view tests mock the backend via `@patch('netbox_pdu_control.views.get_pdu_client')` — no Docker required.
- `testing/configuration.py` is the Django settings file used during CI and Docker test runs.
