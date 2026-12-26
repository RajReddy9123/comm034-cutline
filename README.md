# Cutline

A newspaper editor has three lines beneath a cycling photograph. Each line holds 34 characters. Two captions have the same numbers of words in exactly the same sentence lengths. Only one fits. Select **Try the race set**, then **Compare drafts** and open each card.

[Photo desk](https://cutline-8b9e272f20.azurewebsites.net) · [Edition](https://cutline-8b9e272f20.azurewebsites.net/edition) · [Walkthrough and English subtitles](https://github.com/RajReddy9123/comm034-cutline/releases/tag/v1.0)

Use invented, non-sensitive copy. This is a public demo. Anyone can request publication and see aggregate words. The system persists cleaned filenames, SHA-256 digests, times, sizes and counts. The text itself stays out of the stored records, but short captions may be inferred from them.

## Run the desk

Use a fresh Python 3.12 environment in the project directory.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python server.py
```

Open http://127.0.0.1:5056. The local version uses an in-memory store that resets on exit. It runs an eight-hour background timer. Set CUT_SECONDS to 30 before starting the local server to try a shorter interval. In the browser, try **Edition → Publish drafts**, add a different file, then refresh the edition after the next tick.

## Requests

- GET /examples returns three original, fictional captions. Each request to POST /api/proof carries one UTF-8 .txt file up to 256 KiB. Repeat check to choose any subset of words, starts and lengths. The browser accepts six files and starts up to three independent events at once. Cards retain selection order. A failed upload has its own error.
- GET /api/edition runs queries against the last saved SQL edition. POST /api/edition with a JSON body containing issue set to true requests a new one. The method checks intent and offers no authentication.
- GET /status reports the active storage implementation, package fingerprint and timer setting.

```sh
curl -F caption=@examples/01-Bend.txt -F check=starts -F check=lengths http://127.0.0.1:5056/api/proof
curl -H 'Content-Type: application/json' -d '{"issue":true}' http://127.0.0.1:5056/api/edition
curl http://127.0.0.1:5056/api/edition
```

### Decisions behind the proof

copydesk.py scans tokens once and derives mean, median and population deviation from length bins. The three filename functions expose the required analyses separately. The 127 exclusions in common.txt come from Figure 1 in Andrew Crossan’s COMM034 Coursework 2026. They apply to vocabulary only. Fixed character width is an editorial approximation, especially for wide glyphs. Long words over 96 characters and compressed profiles over 60,000 bytes are rejected.

ledger.py hashes the raw bytes. The first three hexadecimal characters select a table partition. The full digest is the row key. A create-only reservation and conditional ETag updates coordinate competing writers. If a worker fails, an expired claim can be replaced after 60 seconds. A competing caller waits up to 15 seconds before asking for a retry. Version checks prevent stale overwrites. A crash or expiry can require a second scan. Invalidate or namespace the cache before changing token rules.

press.py keeps a small relational reporting database in the private editions/desk-v2.dbz blob. A new database tries DuckDB and falls back to SQLite if the analytical library cannot open. The Azure deployment reported ImportError for DuckDB and uses SQLite. An existing edition keeps its engine. Failed opens stop the update so the stored data survives. GET /api/edition reports the active engine. The manual and timed paths compare ready keys with previously published keys. Each transaction loads up to 32 unseen captions and the full vocabulary and opening counts. Each upload is conditional on the previous version. On conflict the publisher retries from a fresh snapshot, up to three attempts. A full key scan and complete database replacement still cost more as the corpus grows. For a larger desk, move to a change feed and independently partitioned analytical tables.

### Repeat the benchmark

```sh
python measure.py http://127.0.0.1:5056 runs FreshTag
```

Use an unused tag each time. The script adds synthetic data. It verifies all seven selections, rejection codes and equality under renaming. Five rounds compare three serial uploads with three concurrent uploads using warmed sessions and distinct test markers. The request log separates client and server times. Run repeated trials locally to keep the public example small.

## Provision or remove a private copy

Use Terraform 1.9 or later within the 1.x series, Azure CLI, Python as python on PATH and a new working copy. Confirm the intended Azure subscription and permission to create a resource group and scoped role assignments. Register Microsoft.Web, Microsoft.Storage and Microsoft.ManagedIdentity first. Confirm the region supports Python 3.12 on Flex Consumption. This creates billable resources. Keep plans, credentials and state private.

```sh
az account show --query "{name:name, id:id}"
cd infra
export TF_VAR_subscription="$(az account show --query id -o tsv)"
export TF_VAR_tenant="$(az account show --query tenantId -o tsv)"
export TF_VAR_location=spaincentral
export TF_VAR_group=rg-cutline-study
terraform init
terraform workspace new press
terraform validate
terraform plan -out=checked.tfplan
terraform apply checked.tfplan
terraform output -raw url
```

These examples use a POSIX shell and require a dedicated unused group. For later changes reuse the same backend, state and workspace. The archive module owns the table, private containers and writer identity. The root provisions the plan, HTTP and timer runtime, host role and deployment action. The ZIP builder checks content against the plan, handles recognised empty storage placeholders and verifies the live version, schedule and reporting route. The first publication creates the analytical tables.

An optional accelerated trial can set TF_VAR_interval to `0 */2 * * * *`. Remove that override and apply the reviewed default plan to restore `0 0 */8 * * *` for 00:00, 08:00 and 16:00 UTC. Confirm /status after every deployment. To remove a copy, use the original verified subscription and workspace, review `terraform plan -destroy` and run `terraform destroy` only if all stored results can be lost.

## Scope

This implementation uses Azure. The brief calls for Google Cloud for A4 through A6 and its billing data for A7. The alternatives shown here leave those requirements open. The public demo would require authentication, rate limits and retention controls before use with real editorial material.

Generative AI assisted the design, implementation, tests, original illustration, documentation and narrated walkthrough. The Terraform packaging and verification approach adapts a shared deployment utility.
