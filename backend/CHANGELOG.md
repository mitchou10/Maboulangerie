# Changelog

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
