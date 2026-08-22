# Contributing

Contributions must preserve ccm-azure’s offline deterministic source-normalization boundary. A public semantic change requires compatibility review, fixture and schema regeneration, deterministic positive and negative tests, provenance documentation, and completion of the local quality suite.

Do not add Azure SDKs, token discovery, device-code flow, Azure CLI execution, network clients, live Azure calls, database clients, shell execution, random identifiers, wall-clock reads, raw customer exports, or compliance conclusions. Run `ruff check .`, `ruff format --check .`, `mypy src`, `pytest`, and `make package-check` before submitting a pull request.
