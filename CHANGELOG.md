# Changelog

## [0.2.0-rc](https://github.com/mitchou10/Maboulangerie/compare/v0.1.2...v0.2.0-rc) (2026-12-02)


### Features

* add a public GET /api/services endpoint ([aec7989](https://github.com/mitchou10/Maboulangerie/commit/aec79895e239661bd92e68e2b5ed4374b51d8aea))
* add docker-compose for local dev (frontend, backend, redis, keycloak) ([e99331d](https://github.com/mitchou10/Maboulangerie/commit/e99331d80e7c68fbd602bab3826783f2094dfa50))
* add Keycloak BFF authentication to the backend ([804dac8](https://github.com/mitchou10/Maboulangerie/commit/804dac8932cf136943362436a8ab0ffc5a2eac7b))
* expose the backend version on /health ([142e04a](https://github.com/mitchou10/Maboulangerie/commit/142e04a5e10e1fed49e65053faae0c80b8b627db))
* show frontend/backend versions and status in the footer ([a83a827](https://github.com/mitchou10/Maboulangerie/commit/a83a827afae710ecba55bc440bd19d3dbaadb096))
* show the service catalogue on the landing page ([313539b](https://github.com/mitchou10/Maboulangerie/commit/313539bdc43841f8529e7ee1262700d56d85e556))
* wire the frontend to the BFF session (login/logout) ([998ede3](https://github.com/mitchou10/Maboulangerie/commit/998ede37271079ba09a5701506ce45e505f0095d))


### Code Refactoring

* move /health to its own router with a Pydantic schema ([157895f](https://github.com/mitchou10/Maboulangerie/commit/157895f6806ba44365708d0618ed6b10807b9029))

## [0.1.2](https://github.com/mitchou10/Maboulangerie/compare/v0.1.1...v0.1.2) (2026-12-02)


### Bug Fixes

* force corepack install over existing yarn shim ([cbb8e33](https://github.com/mitchou10/Maboulangerie/commit/cbb8e331da4ffe85b58f4977ee0a0f5dea3c1e94))
* upgrade apk packages in frontend runtime image ([5516beb](https://github.com/mitchou10/Maboulangerie/commit/5516beb613c5e973535dfec4f771a34720fdd9aa))

## [0.1.1](https://github.com/mitchou10/Maboulangerie/compare/v0.1.0...v0.1.1) (2026-12-02)


### Bug Fixes

* install corepack explicitly in frontend image ([791e052](https://github.com/mitchou10/Maboulangerie/commit/791e0523474794b4133f6b2762e4f595ee9a77c0))

## 0.1.0 (2026-12-02)


### Features

* set up CI/CD and per-service releases for frontend, backend and worker/ocr ([b65e774](https://github.com/mitchou10/Maboulangerie/commit/b65e7741380112ca75b4acc7a7704bd7462d7c39))


### Bug Fixes

* grant pull-requests write to Trivy scans and fix commit lint ([4dfb1ed](https://github.com/mitchou10/Maboulangerie/commit/4dfb1edc5d73093fe9872979c78db57d325eaee5))
