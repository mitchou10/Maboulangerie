# Changelog

## [0.8.0](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.7.1...backend-v0.8.0) (2026-12-09)


### Features

* add a profile page with the roles and groups of the user ([1f416dc](https://github.com/mitchou10/Maboulangerie/commit/1f416dcd9f9328773da2874981e4b0b339c61b29))

## [0.7.1](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.7.0...backend-v0.7.1) (2026-12-06)


### Bug Fixes

* **ci:** allow the model checksums in gitleaks, and fix a flaky backend test ([928b763](https://github.com/mitchou10/Maboulangerie/commit/928b7636c3df9ab63ae842d92d4934709767d736))

## [0.7.0](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.6.0...backend-v0.7.0) (2026-12-06)


### Features

* **backend:** wait and run times, state of the queues, place in line and time left ([77f877c](https://github.com/mitchou10/Maboulangerie/commit/77f877c2174be6698f4dfa4f8a2c0b4e2203a217)), closes [#64](https://github.com/mitchou10/Maboulangerie/issues/64)

## [0.6.0](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.5.0...backend-v0.6.0) (2026-12-06)


### Features

* **backend:** store and expose the energy and the CO2 of each task ([ad6b675](https://github.com/mitchou10/Maboulangerie/commit/ad6b6759f98f8e8d9e2a3baf43743484865ed03c)), closes [#61](https://github.com/mitchou10/Maboulangerie/issues/61)

## [0.5.0](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.4.0...backend-v0.5.0) (2026-12-03)


### Features

* **backend:** search the services and read one of them ([5788272](https://github.com/mitchou10/Maboulangerie/commit/5788272f1b60cd13ca3493086ee95f033c0762e8))
* **backend:** serve an mcp server opened by api keys ([c5a5f44](https://github.com/mitchou10/Maboulangerie/commit/c5a5f4461af41e728d3edf833d2d03fe24fc48be))

## [0.4.0](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.3.0...backend-v0.4.0) (2026-12-02)


### Features

* **backend:** service types, celery or simple (a broker queue) ([8792e0d](https://github.com/mitchou10/Maboulangerie/commit/8792e0d0d6655e1fd93a0fcf7041c180b0d0ae8b))

## [0.3.0](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.2.0...backend-v0.3.0) (2026-12-02)


### Features

* add API keys for people and groups, and one queue per service ([56ebb4c](https://github.com/mitchou10/Maboulangerie/commit/56ebb4ce352cd52b06c625f5441d127065d886ea))
* **backend:** add a services registry with worker keys and group access ([0453fcb](https://github.com/mitchou10/Maboulangerie/commit/0453fcbb357d9f6874301be8b8884ac9a524c898))
* **backend:** add endpoint to list the caller's own groups ([8fbc42d](https://github.com/mitchou10/Maboulangerie/commit/8fbc42da272bd8c1bb4a6dc76cb96aa5cbe9d75f))
* **backend:** add group and membership management routes ([c067882](https://github.com/mitchou10/Maboulangerie/commit/c06788284a136cedc47534b8cd88d017213597ca))
* **backend:** add group rate limits and paginate group lists ([e3d06de](https://github.com/mitchou10/Maboulangerie/commit/e3d06de77f5022f29bb8d300f747b0252bb59ac0))
* **backend:** add postgres data model for groups ([2928a87](https://github.com/mitchou10/Maboulangerie/commit/2928a87d960fa563a3effca7a517582fb964107a))
* **backend:** add role to group membership ([d1a322e](https://github.com/mitchou10/Maboulangerie/commit/d1a322e2d64da335d420475a3ef93e95ba59edfa))
* **backend:** tasks dashboard stats, and scope/task_name filters on the task list ([996dbfd](https://github.com/mitchou10/Maboulangerie/commit/996dbfd99483d39c78bb20e8d75ab657bebc93d2))
* **backend:** wire postgres service into compose and CI ([30d57c5](https://github.com/mitchou10/Maboulangerie/commit/30d57c596e7f57916aae5df6f01db9ff89b66f01))
* run tasks on services, with progress, logs and encrypted data ([b361794](https://github.com/mitchou10/Maboulangerie/commit/b361794843333b089b0d786ab8e6da4d9dde44ad))
* services declare their input and output as JSON Schema ([3e24fc1](https://github.com/mitchou10/Maboulangerie/commit/3e24fc116dcaedd5ba705643d8212bef7c81e856))
* workers declare the tasks of their service, each with its own contract ([b6ca7cf](https://github.com/mitchou10/Maboulangerie/commit/b6ca7cfd27ba64648aa75e184f3359e0e6f1a0a2))


### Bug Fixes

* no seeded service, a worker service in compose, clearer wrong-key error ([5dc95f4](https://github.com/mitchou10/Maboulangerie/commit/5dc95f4811ff5208bec0f75c1d453fe4579771b4))

## [0.3.0-rc.1](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.3.0-rc...backend-v0.3.0-rc.1) (2026-12-02)


### Features

* add API keys for people and groups, and one queue per service ([8ef7736](https://github.com/mitchou10/Maboulangerie/commit/8ef773644cb208cfbf9108d2425eae613926116e))
* **backend:** add a services registry with worker keys and group access ([2f4ec4a](https://github.com/mitchou10/Maboulangerie/commit/2f4ec4ae71033c13e33fe34810acfb54bdab467d))
* **backend:** add group rate limits and paginate group lists ([2ee692e](https://github.com/mitchou10/Maboulangerie/commit/2ee692e37cb50139f12f865abe3c19d6d9ecb750))
* **backend:** tasks dashboard stats, and scope/task_name filters on the task list ([41b0d9d](https://github.com/mitchou10/Maboulangerie/commit/41b0d9d31098e63172702d909d2aca42c709586e))
* run tasks on services, with progress, logs and encrypted data ([6fc8fbd](https://github.com/mitchou10/Maboulangerie/commit/6fc8fbdb3b7b40cbc1f2d3481664b0b72808d866))
* services declare their input and output as JSON Schema ([1ff332d](https://github.com/mitchou10/Maboulangerie/commit/1ff332dd86a1761d1692c0496d2d9e60fd7d4851))
* workers declare the tasks of their service, each with its own contract ([c92e27a](https://github.com/mitchou10/Maboulangerie/commit/c92e27a62f3ab1bc8d8a35175511199596600ee0))


### Bug Fixes

* no seeded service, a worker service in compose, clearer wrong-key error ([3c34152](https://github.com/mitchou10/Maboulangerie/commit/3c34152d60b27c2ebe4ca4d3fe53e45c6861eb9e))

## [0.3.0-rc](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.2.0...backend-v0.3.0-rc) (2026-12-02)


### Features

* **backend:** add endpoint to list the caller's own groups ([97a7cc5](https://github.com/mitchou10/Maboulangerie/commit/97a7cc5cd5f5c802b347b3d9be1dc4155a218d4b))
* **backend:** add group and membership management routes ([7319b67](https://github.com/mitchou10/Maboulangerie/commit/7319b67f3a5b8b7537470c68bed22c3ca80f13e4))
* **backend:** add postgres data model for groups ([6be9a97](https://github.com/mitchou10/Maboulangerie/commit/6be9a977596e198cb5135c379e760e5317d65a68))
* **backend:** add role to group membership ([5a6be0d](https://github.com/mitchou10/Maboulangerie/commit/5a6be0d1b1ea01ce575320401232dbdbdb89920c))
* **backend:** wire postgres service into compose and CI ([b9b8abb](https://github.com/mitchou10/Maboulangerie/commit/b9b8abb1bc3ce9c83fd554c959de4b7b1392d3e1))

## [0.2.0](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.1.0...backend-v0.2.0) (2026-12-02)


### Features

* add a public GET /api/services endpoint ([2231473](https://github.com/mitchou10/Maboulangerie/commit/2231473dec7d59bf327e6c52a1ed5a3e82a03e5b))
* add Keycloak BFF authentication to the backend ([6f26a5f](https://github.com/mitchou10/Maboulangerie/commit/6f26a5fbb4849152cfc9b12b5dfdd2c92db7e5fa))
* expose the backend version on /health ([85f8ebf](https://github.com/mitchou10/Maboulangerie/commit/85f8ebf5a88a3ae97ca16fdba9bbcd58c54ddef6))


### Code Refactoring

* move /health to its own router with a Pydantic schema ([3c73395](https://github.com/mitchou10/Maboulangerie/commit/3c73395af9ce29d086489ebdc9450983874476ce))

## [0.2.0-rc](https://github.com/mitchou10/Maboulangerie/compare/backend-v0.1.0...backend-v0.2.0-rc) (2026-12-02)


### Features

* add a public GET /api/services endpoint ([aec7989](https://github.com/mitchou10/Maboulangerie/commit/aec79895e239661bd92e68e2b5ed4374b51d8aea))
* add Keycloak BFF authentication to the backend ([804dac8](https://github.com/mitchou10/Maboulangerie/commit/804dac8932cf136943362436a8ab0ffc5a2eac7b))
* expose the backend version on /health ([142e04a](https://github.com/mitchou10/Maboulangerie/commit/142e04a5e10e1fed49e65053faae0c80b8b627db))


### Code Refactoring

* move /health to its own router with a Pydantic schema ([157895f](https://github.com/mitchou10/Maboulangerie/commit/157895f6806ba44365708d0618ed6b10807b9029))

## 0.1.0 (2026-12-02)


### Features

* set up CI/CD and per-service releases for frontend, backend and worker/ocr ([b65e774](https://github.com/mitchou10/Maboulangerie/commit/b65e7741380112ca75b4acc7a7704bd7462d7c39))
