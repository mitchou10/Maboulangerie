# Changelog

## [0.9.0](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.8.1...frontend-v0.9.0) (2026-12-10)


### Features

* **frontend:** make the sidebar collapsible ([c060918](https://github.com/mitchou10/Maboulangerie/commit/c060918e91c9b15feb8a511322ca1fb36b27872e))

## [0.8.1](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.8.0...frontend-v0.8.1) (2026-12-10)


### Bug Fixes

* **frontend:** show icons offline with DSFR icons and align the header logo to the left ([d96b433](https://github.com/mitchou10/Maboulangerie/commit/d96b433c3f8dfe93c6424f46b560d9d2bb2d2b70))

## [0.8.0](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.7.0...frontend-v0.8.0) (2026-12-09)


### Features

* **frontend:** add a tutorials page to add a worker and to use the tasks ([34deda8](https://github.com/mitchou10/Maboulangerie/commit/34deda88adeb111c3ffd842ced1fbd35b497cd64))

## [0.7.0](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.6.1...frontend-v0.7.0) (2026-12-09)


### Features

* add a profile page with the roles and groups of the user ([1f416dc](https://github.com/mitchou10/Maboulangerie/commit/1f416dcd9f9328773da2874981e4b0b339c61b29))

## [0.6.1](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.6.0...frontend-v0.6.1) (2026-12-09)


### Bug Fixes

* **frontend:** replace the footer with an about entry in the profile menu ([21d22d3](https://github.com/mitchou10/Maboulangerie/commit/21d22d30d88e053de62b9234463143e1165d49ed))

## [0.6.0](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.5.0...frontend-v0.6.0) (2026-12-06)


### Features

* **frontend:** show the queue, the wait and the run of the tasks, with live updates ([5c55803](https://github.com/mitchou10/Maboulangerie/commit/5c558031b84ec47d09cd7973800bb2514be420fb)), closes [#65](https://github.com/mitchou10/Maboulangerie/issues/65)

## [0.5.0](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.4.0...frontend-v0.5.0) (2026-12-06)


### Features

* **frontend:** show the energy and the CO2 of the tasks, and the hardware of the workers ([33c1265](https://github.com/mitchou10/Maboulangerie/commit/33c1265ef2b430c2e2fd3c834c532d8c845213d9)), closes [#63](https://github.com/mitchou10/Maboulangerie/issues/63)

## [0.4.0](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.3.0...frontend-v0.4.0) (2026-12-02)


### Features

* **frontend:** show the type of a service ([e0bbab9](https://github.com/mitchou10/Maboulangerie/commit/e0bbab9d19c4c62f96be17495014403c99922d66))

## [0.3.0](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.2.0...frontend-v0.3.0) (2026-12-02)


### Features

* add API keys for people and groups, and one queue per service ([56ebb4c](https://github.com/mitchou10/Maboulangerie/commit/56ebb4ce352cd52b06c625f5441d127065d886ea))
* **frontend:** add app shell with a sidebar and profile menu ([0c528c9](https://github.com/mitchou10/Maboulangerie/commit/0c528c9626712df08a7fb0f5158370067753d9ff))
* **frontend:** add Groupes and Administration pages ([9815dbc](https://github.com/mitchou10/Maboulangerie/commit/9815dbc487f19ea2fd5f061e3eb84947f571678c))
* **frontend:** add services and worker keys pages ([7ef6cf3](https://github.com/mitchou10/Maboulangerie/commit/7ef6cf3a1eef54cfab1728b76ffd0b55eab22d8a))
* **frontend:** add vue-router and a groups composable ([9d50aa0](https://github.com/mitchou10/Maboulangerie/commit/9d50aa012f416e2da075255b6570357c32b79479))
* **frontend:** available tasks of a service as paginated cards with a curl example ([3e4b380](https://github.com/mitchou10/Maboulangerie/commit/3e4b3804725e7865bae9de052c0a0e246d7c515e))
* **frontend:** make administration sections routed tabs ([f06e5b6](https://github.com/mitchou10/Maboulangerie/commit/f06e5b6618b496135a1437e74a1a71d69fb73948))
* **frontend:** paginated task runs and their logs in the service modal ([ccf13ba](https://github.com/mitchou10/Maboulangerie/commit/ccf13ba11f2105c1125e108973b4094e4be6b00a))
* **frontend:** show groups as paginated cards with a members modal ([bbcca68](https://github.com/mitchou10/Maboulangerie/commit/bbcca68e37928c65721975c4950eb28ec7837e00))
* **frontend:** show tasks as paginated cards with a detail window ([0e04548](https://github.com/mitchou10/Maboulangerie/commit/0e045484e27257bb44232e41f89a8df1d2d36aa5))
* **frontend:** tasks dashboard with usage, durations and errors per task and service ([2fad82b](https://github.com/mitchou10/Maboulangerie/commit/2fad82be24dc7dee0cb80d0b20e5e789ac5c589e))
* services declare their input and output as JSON Schema ([3e24fc1](https://github.com/mitchou10/Maboulangerie/commit/3e24fc116dcaedd5ba705643d8212bef7c81e856))
* workers declare the tasks of their service, each with its own contract ([b6ca7cf](https://github.com/mitchou10/Maboulangerie/commit/b6ca7cfd27ba64648aa75e184f3359e0e6f1a0a2))


### Bug Fixes

* **frontend:** pin the footer to the bottom of the viewport ([359beba](https://github.com/mitchou10/Maboulangerie/commit/359beba4e98698719af348b8bb50aa1bff860144))


### Code Refactoring

* **frontend:** extract CreateGroupForm into its own component ([1edb92e](https://github.com/mitchou10/Maboulangerie/commit/1edb92ebf9b3e65416d4bd622c60a33039c29040))

## [0.3.0-rc.1](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.3.0-rc...frontend-v0.3.0-rc.1) (2026-12-02)


### Features

* add API keys for people and groups, and one queue per service ([8ef7736](https://github.com/mitchou10/Maboulangerie/commit/8ef773644cb208cfbf9108d2425eae613926116e))
* **frontend:** add services and worker keys pages ([4a74008](https://github.com/mitchou10/Maboulangerie/commit/4a740087642ec3e6811273339be57afed08bc82a))
* **frontend:** available tasks of a service as paginated cards with a curl example ([33f1361](https://github.com/mitchou10/Maboulangerie/commit/33f1361e193677c1de652c1e90f5a7cb3d402d21))
* **frontend:** paginated task runs and their logs in the service modal ([1d75752](https://github.com/mitchou10/Maboulangerie/commit/1d757522073de799b86fc31e70b6cbe4458ccf70))
* **frontend:** show groups as paginated cards with a members modal ([d7eb3ca](https://github.com/mitchou10/Maboulangerie/commit/d7eb3ca10e2b67e960ccea18646420b801742b82))
* **frontend:** show tasks as paginated cards with a detail window ([9a960a1](https://github.com/mitchou10/Maboulangerie/commit/9a960a13187927f1484c5b6e37c802c0eb9d7fb5))
* **frontend:** tasks dashboard with usage, durations and errors per task and service ([e2191e9](https://github.com/mitchou10/Maboulangerie/commit/e2191e9df3b0c00829b2f0008e30d4c8a2f0ef42))
* services declare their input and output as JSON Schema ([1ff332d](https://github.com/mitchou10/Maboulangerie/commit/1ff332dd86a1761d1692c0496d2d9e60fd7d4851))
* workers declare the tasks of their service, each with its own contract ([c92e27a](https://github.com/mitchou10/Maboulangerie/commit/c92e27a62f3ab1bc8d8a35175511199596600ee0))

## [0.3.0-rc](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.2.0...frontend-v0.3.0-rc) (2026-12-02)


### Features

* **frontend:** add app shell with a sidebar and profile menu ([bfbfaa4](https://github.com/mitchou10/Maboulangerie/commit/bfbfaa4008dc49457cb125229b93bd74736b0973))
* **frontend:** add Groupes and Administration pages ([f65d31d](https://github.com/mitchou10/Maboulangerie/commit/f65d31dc16e7883f9e3374e75416f75281e1a472))
* **frontend:** add vue-router and a groups composable ([fe4ec00](https://github.com/mitchou10/Maboulangerie/commit/fe4ec00b6c3e156d3c91eb57ba1eeb6ce06f7865))
* **frontend:** make administration sections routed tabs ([a0fef8e](https://github.com/mitchou10/Maboulangerie/commit/a0fef8e27e06129bfbca8f1b9081fa98c8e6979a))


### Bug Fixes

* **frontend:** pin the footer to the bottom of the viewport ([052bc93](https://github.com/mitchou10/Maboulangerie/commit/052bc93856c61001f844142a79c09c4a73758e93))


### Code Refactoring

* **frontend:** extract CreateGroupForm into its own component ([f6ca781](https://github.com/mitchou10/Maboulangerie/commit/f6ca7817f50d6d188ad644419789ade35514f69d))

## [0.2.0](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.1.2...frontend-v0.2.0) (2026-12-02)


### Features

* show frontend/backend versions and status in the footer ([d295a85](https://github.com/mitchou10/Maboulangerie/commit/d295a85b739f29516af5874f8314465980ba87bd))
* show the service catalogue on the landing page ([ac48d31](https://github.com/mitchou10/Maboulangerie/commit/ac48d3192c93a750ddd739167e42483571097ed0))
* wire the frontend to the BFF session (login/logout) ([8c706d3](https://github.com/mitchou10/Maboulangerie/commit/8c706d3e9e5a99c5784f88d319ffa6c739c1d181))

## [0.2.0-rc](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.1.2...frontend-v0.2.0-rc) (2026-12-02)


### Features

* show frontend/backend versions and status in the footer ([a83a827](https://github.com/mitchou10/Maboulangerie/commit/a83a827afae710ecba55bc440bd19d3dbaadb096))
* show the service catalogue on the landing page ([313539b](https://github.com/mitchou10/Maboulangerie/commit/313539bdc43841f8529e7ee1262700d56d85e556))
* wire the frontend to the BFF session (login/logout) ([998ede3](https://github.com/mitchou10/Maboulangerie/commit/998ede37271079ba09a5701506ce45e505f0095d))

## [0.1.2](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.1.1...frontend-v0.1.2) (2026-12-02)


### Bug Fixes

* force corepack install over existing yarn shim ([cbb8e33](https://github.com/mitchou10/Maboulangerie/commit/cbb8e331da4ffe85b58f4977ee0a0f5dea3c1e94))
* upgrade apk packages in frontend runtime image ([5516beb](https://github.com/mitchou10/Maboulangerie/commit/5516beb613c5e973535dfec4f771a34720fdd9aa))

## [0.1.1](https://github.com/mitchou10/Maboulangerie/compare/frontend-v0.1.0...frontend-v0.1.1) (2026-12-02)


### Bug Fixes

* install corepack explicitly in frontend image ([791e052](https://github.com/mitchou10/Maboulangerie/commit/791e0523474794b4133f6b2762e4f595ee9a77c0))

## 0.1.0 (2026-12-02)


### Features

* set up CI/CD and per-service releases for frontend, backend and worker/ocr ([b65e774](https://github.com/mitchou10/Maboulangerie/commit/b65e7741380112ca75b4acc7a7704bd7462d7c39))
