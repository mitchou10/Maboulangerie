# Changelog

## [0.3.0](https://github.com/mitchou10/Maboulangerie/compare/sdk-v0.2.0...sdk-v0.3.0) (2026-12-06)


### Features

* **sdk:** measure the energy and the CO2 of each task, and tell the hardware ([77d124b](https://github.com/mitchou10/Maboulangerie/commit/77d124be41bd0837dae239f081b9f0a6e352c12b)), closes [#62](https://github.com/mitchou10/Maboulangerie/issues/62)

## [0.2.0](https://github.com/mitchou10/Maboulangerie/compare/sdk-v0.1.0...sdk-v0.2.0) (2026-12-03)


### Features

* add API keys for people and groups, and one queue per service ([56ebb4c](https://github.com/mitchou10/Maboulangerie/commit/56ebb4ce352cd52b06c625f5441d127065d886ea))
* run tasks on services, with progress, logs and encrypted data ([b361794](https://github.com/mitchou10/Maboulangerie/commit/b361794843333b089b0d786ab8e6da4d9dde44ad))
* **sdk:** add maboulangerie-sdk so workers register and send heartbeats ([beddcd6](https://github.com/mitchou10/Maboulangerie/commit/beddcd6dfead8c782c9e273216841d72eee5eae6))
* **sdk:** client Python pour lancer des tâches et lire leur résultat ([#49](https://github.com/mitchou10/Maboulangerie/issues/49)) ([6320387](https://github.com/mitchou10/Maboulangerie/commit/632038734c5f14565ee7da190278144275d6846a))
* **sdk:** simple workers that consume a broker queue ([bc51014](https://github.com/mitchou10/Maboulangerie/commit/bc510141711cc1ec0e1a295972af4215efb97619))
* services declare their input and output as JSON Schema ([3e24fc1](https://github.com/mitchou10/Maboulangerie/commit/3e24fc116dcaedd5ba705643d8212bef7c81e856))
* workers declare the tasks of their service, each with its own contract ([b6ca7cf](https://github.com/mitchou10/Maboulangerie/commit/b6ca7cfd27ba64648aa75e184f3359e0e6f1a0a2))


### Bug Fixes

* no seeded service, a worker service in compose, clearer wrong-key error ([5dc95f4](https://github.com/mitchou10/Maboulangerie/commit/5dc95f4811ff5208bec0f75c1d453fe4579771b4))
