# Changelog

## [0.29.0](https://github.com/mitchou10/Maboulangerie/compare/v0.28.1...v0.29.0) (2026-12-10)


### Features

* **frontend:** make the sidebar collapsible ([c060918](https://github.com/mitchou10/Maboulangerie/commit/c060918e91c9b15feb8a511322ca1fb36b27872e))

## [0.28.1](https://github.com/mitchou10/Maboulangerie/compare/v0.28.0...v0.28.1) (2026-12-10)


### Bug Fixes

* **frontend:** show icons offline with DSFR icons and align the header logo to the left ([d96b433](https://github.com/mitchou10/Maboulangerie/commit/d96b433c3f8dfe93c6424f46b560d9d2bb2d2b70))

## [0.28.0](https://github.com/mitchou10/Maboulangerie/compare/v0.27.0...v0.28.0) (2026-12-09)


### Features

* **frontend:** add a tutorials page to add a worker and to use the tasks ([34deda8](https://github.com/mitchou10/Maboulangerie/commit/34deda88adeb111c3ffd842ced1fbd35b497cd64))


### Bug Fixes

* **chart:** run rustfs under the restricted pod security and read its credentials from the s3 secret ([284d85f](https://github.com/mitchou10/Maboulangerie/commit/284d85f2bbf6e3b404cca2920657ffd6fca315c2))
* **chart:** set resources on the redis init container and the rustfs pods for the namespace quota ([a422f37](https://github.com/mitchou10/Maboulangerie/commit/a422f37b526639a633919efd1d96a7115038d039))

## [0.27.0](https://github.com/mitchou10/Maboulangerie/compare/v0.26.3...v0.27.0) (2026-12-09)


### Features

* add a profile page with the roles and groups of the user ([1f416dc](https://github.com/mitchou10/Maboulangerie/commit/1f416dcd9f9328773da2874981e4b0b339c61b29))

## [0.26.3](https://github.com/mitchou10/Maboulangerie/compare/v0.26.2...v0.26.3) (2026-12-09)


### Bug Fixes

* **frontend:** replace the footer with an about entry in the profile menu ([21d22d3](https://github.com/mitchou10/Maboulangerie/commit/21d22d30d88e053de62b9234463143e1165d49ed))

## [0.26.2](https://github.com/mitchou10/Maboulangerie/compare/v0.26.1...v0.26.2) (2026-12-09)


### Bug Fixes

* **chart:** read db-infos from the db-appuser Vault path ([7a68347](https://github.com/mitchou10/Maboulangerie/commit/7a683476a134a186fd166084f4410daca24baba1))
* **chart:** run the migration after install and wait for postgres ([1fd2ff5](https://github.com/mitchou10/Maboulangerie/commit/1fd2ff5432c87e107544808ea873dab110530032))
* **chart:** use a single ingress in the common values ([c09a352](https://github.com/mitchou10/Maboulangerie/commit/c09a352a6767ec77303f26200b5b3b29aa73fd0d))

## [0.26.1](https://github.com/mitchou10/Maboulangerie/compare/v0.26.0...v0.26.1) (2026-12-09)


### Bug Fixes

* **chart:** read the common values secrets from Vault, like Muffin ([205cdaf](https://github.com/mitchou10/Maboulangerie/commit/205cdaf9e5796e0ea4df92d0f75e9671d4184c25))

## [0.26.0](https://github.com/mitchou10/Maboulangerie/compare/v0.25.0...v0.26.0) (2026-12-09)


### Features

* **chart:** enable the workers in the common values ([21dbb64](https://github.com/mitchou10/Maboulangerie/commit/21dbb64ab7be9455f41b19f94ade3b63d2d395f3))
* **chart:** use RustFS for S3 and a password-protected Redis in the common values ([02f5c5f](https://github.com/mitchou10/Maboulangerie/commit/02f5c5f70b28fc645e14f058d1b21b11d04a035b))

## [0.25.0](https://github.com/mitchou10/Maboulangerie/compare/v0.24.0...v0.25.0) (2026-12-06)


### Features

* **worker:** add a prompt-guard worker that detects prompt injections in a text ([b331379](https://github.com/mitchou10/Maboulangerie/commit/b331379493d950bb2fa421700b1e80baa9c44c65)), closes [#80](https://github.com/mitchou10/Maboulangerie/issues/80)


### Bug Fixes

* **ci:** allow the model checksums in gitleaks, and fix a flaky backend test ([928b763](https://github.com/mitchou10/Maboulangerie/commit/928b7636c3df9ab63ae842d92d4934709767d736))

## [0.24.0](https://github.com/mitchou10/Maboulangerie/compare/v0.23.0...v0.24.0) (2026-12-06)


### Features

* **frontend:** show the queue, the wait and the run of the tasks, with live updates ([5c55803](https://github.com/mitchou10/Maboulangerie/commit/5c558031b84ec47d09cd7973800bb2514be420fb)), closes [#65](https://github.com/mitchou10/Maboulangerie/issues/65)

## [0.23.0](https://github.com/mitchou10/Maboulangerie/compare/v0.22.0...v0.23.0) (2026-12-06)


### Features

* **backend:** wait and run times, state of the queues, place in line and time left ([77f877c](https://github.com/mitchou10/Maboulangerie/commit/77f877c2174be6698f4dfa4f8a2c0b4e2203a217)), closes [#64](https://github.com/mitchou10/Maboulangerie/issues/64)

## [0.22.0](https://github.com/mitchou10/Maboulangerie/compare/v0.21.0...v0.22.0) (2026-12-06)


### Features

* **frontend:** show the energy and the CO2 of the tasks, and the hardware of the workers ([33c1265](https://github.com/mitchou10/Maboulangerie/commit/33c1265ef2b430c2e2fd3c834c532d8c845213d9)), closes [#63](https://github.com/mitchou10/Maboulangerie/issues/63)

## [0.21.0](https://github.com/mitchou10/Maboulangerie/compare/v0.20.0...v0.21.0) (2026-12-06)


### Features

* **sdk:** measure the energy and the CO2 of each task, and tell the hardware ([77d124b](https://github.com/mitchou10/Maboulangerie/commit/77d124be41bd0837dae239f081b9f0a6e352c12b)), closes [#62](https://github.com/mitchou10/Maboulangerie/issues/62)

## [0.20.0](https://github.com/mitchou10/Maboulangerie/compare/v0.19.0...v0.20.0) (2026-12-06)


### Features

* **backend:** store and expose the energy and the CO2 of each task ([ad6b675](https://github.com/mitchou10/Maboulangerie/commit/ad6b6759f98f8e8d9e2a3baf43743484865ed03c)), closes [#61](https://github.com/mitchou10/Maboulangerie/issues/61)

## [0.19.0](https://github.com/mitchou10/Maboulangerie/compare/v0.18.0...v0.19.0) (2026-12-06)


### Features

* **worker:** add a corners worker that finds the four corners of a document ([#60](https://github.com/mitchou10/Maboulangerie/issues/60)) ([e80d995](https://github.com/mitchou10/Maboulangerie/commit/e80d9956d17cafae15a5ff75f76fcea05dc5f35b))

## [0.18.0](https://github.com/mitchou10/Maboulangerie/compare/v0.17.0...v0.18.0) (2026-12-06)


### Features

* **layout:** rendre l'ordre de lecture et la taille de l'image ([31aed35](https://github.com/mitchou10/Maboulangerie/commit/31aed350de1b17f44d6b3ed32a6320aed738ce3e)), closes [#57](https://github.com/mitchou10/Maboulangerie/issues/57)

## [0.17.0](https://github.com/mitchou10/Maboulangerie/compare/v0.16.0...v0.17.0) (2026-12-03)


### Features

* **worker:** add a tts worker that speaks french text with kitten tts ([#55](https://github.com/mitchou10/Maboulangerie/issues/55)) ([e8737aa](https://github.com/mitchou10/Maboulangerie/commit/e8737aa32d464afdd9642677666cdfb668c5c278))

## [0.16.0](https://github.com/mitchou10/Maboulangerie/compare/v0.15.0...v0.16.0) (2026-12-03)


### Features

* **worker:** worker stt pour transcrire l'audio avec Whistle ([#53](https://github.com/mitchou10/Maboulangerie/issues/53)) ([c8418a9](https://github.com/mitchou10/Maboulangerie/commit/c8418a939379ed0ef8a74e4f43279a514a683441))

## [0.15.0](https://github.com/mitchou10/Maboulangerie/compare/v0.14.0...v0.15.0) (2026-12-03)


### Features

* **sdk:** client Python pour lancer des tâches et lire leur résultat ([#49](https://github.com/mitchou10/Maboulangerie/issues/49)) ([6320387](https://github.com/mitchou10/Maboulangerie/commit/632038734c5f14565ee7da190278144275d6846a))

## [0.14.0](https://github.com/mitchou10/Maboulangerie/compare/v0.13.0...v0.14.0) (2026-12-03)


### Features

* **backend:** search the services and read one of them ([5788272](https://github.com/mitchou10/Maboulangerie/commit/5788272f1b60cd13ca3493086ee95f033c0762e8))
* **backend:** serve an mcp server opened by api keys ([c5a5f44](https://github.com/mitchou10/Maboulangerie/commit/c5a5f4461af41e728d3edf833d2d03fe24fc48be))

## [0.13.0](https://github.com/mitchou10/Maboulangerie/compare/v0.12.0...v0.13.0) (2026-12-03)


### Features

* **chart:** deploy the vlm worker ([9c7b834](https://github.com/mitchou10/Maboulangerie/commit/9c7b834c75f6f470d0e43f827a5ffa75de02182e))
* **worker:** read formulas, tables, charts and images with a vlm ([5a93911](https://github.com/mitchou10/Maboulangerie/commit/5a93911020b4f83763d46c13765482b2a845634f))


### Dependencies

* **compose:** add the vlm worker ([5a00a9c](https://github.com/mitchou10/Maboulangerie/commit/5a00a9c3d6df478b5cae13484063f650d14b8cb5))

## [0.12.0](https://github.com/mitchou10/Maboulangerie/compare/v0.11.0...v0.12.0) (2026-12-03)


### Features

* **chart:** deploy the tables worker ([cc85b2a](https://github.com/mitchou10/Maboulangerie/commit/cc85b2a0e617d0aed6c68ee3ebc286e77229ed14))
* **worker:** recognise the tables of a layout analysis ([3276682](https://github.com/mitchou10/Maboulangerie/commit/32766827ce6931ae1f29ae11223dc5871f171ee5))


### Dependencies

* **compose:** add the tables worker ([b6e9ce6](https://github.com/mitchou10/Maboulangerie/commit/b6e9ce6f2c0b5513b16049de699ae55c1cb31c3c))

## [0.11.0](https://github.com/mitchou10/Maboulangerie/compare/v0.10.0...v0.11.0) (2026-12-03)


### Features

* **chart:** deploy the spreadsheet worker ([397fea7](https://github.com/mitchou10/Maboulangerie/commit/397fea7a57fb8ce936bdd82a76c47cefbbac20c4))
* **worker:** profile, query and chart tabular files ([300c739](https://github.com/mitchou10/Maboulangerie/commit/300c739314415966b2d5cf21c43d9f4a8a0dbd7a))


### Dependencies

* **compose:** add the spreadsheet worker ([3de41bb](https://github.com/mitchou10/Maboulangerie/commit/3de41bb898407011f8ff2ca6432f59c41af5d07c))

## [0.10.0](https://github.com/mitchou10/Maboulangerie/compare/v0.9.0...v0.10.0) (2026-12-03)


### Features

* **chart:** deploy the anonymiser worker ([75e3aef](https://github.com/mitchou10/Maboulangerie/commit/75e3aef7e1119be8e52e671a8be3e4f4899f6b77))
* **worker:** anonymise an image by blurring, filling or replacing areas ([f10ac99](https://github.com/mitchou10/Maboulangerie/commit/f10ac99bc5f752e74ce1a7e05636bbe4ffa7db76))


### Dependencies

* **compose:** add the anonymiser worker ([b9fb2ac](https://github.com/mitchou10/Maboulangerie/commit/b9fb2ac1055e60532b0e090ed2ca42ebf1a84595))

## [0.9.0](https://github.com/mitchou10/Maboulangerie/compare/v0.8.0...v0.9.0) (2026-12-03)


### Features

* **chart:** deploy the entities worker ([5626069](https://github.com/mitchou10/Maboulangerie/commit/562606955d3c542a9bb429c189f821e3a674131b))
* **worker:** extract entities from the OCR of a document with GLiNER2 ([8688054](https://github.com/mitchou10/Maboulangerie/commit/8688054dfd699c6430d4b965a7358eb86305ae59))


### Bug Fixes

* **worker:** keep the OCR image on Python 3.14 ([1e3572f](https://github.com/mitchou10/Maboulangerie/commit/1e3572f7acab1f073beacb05405924c8a436bfaf))


### Dependencies

* **compose:** add the entities worker ([6d4e7dd](https://github.com/mitchou10/Maboulangerie/commit/6d4e7ddd5323eab9313ac87b8f88b4b4fc188393))

## [0.8.0](https://github.com/mitchou10/Maboulangerie/compare/v0.7.0...v0.8.0) (2026-12-03)


### Features

* **chart:** deploy the layout worker ([dd7664e](https://github.com/mitchou10/Maboulangerie/commit/dd7664e8374f5b84e60bf84f1e35c2586be13463))
* **worker:** analyse the layout of an image with PP-StructureV3 ([89b4011](https://github.com/mitchou10/Maboulangerie/commit/89b4011dc0ad98507eeeef8cc4cebc0e67dfce76))


### Dependencies

* **compose:** add the layout worker ([c323e12](https://github.com/mitchou10/Maboulangerie/commit/c323e12168b38e9ca53c0ba6920e5e5165ad601a))

## [0.7.0](https://github.com/mitchou10/Maboulangerie/compare/v0.6.0...v0.7.0) (2026-12-03)


### Features

* **chart:** configure the storage and the resources of the OCR worker ([f1e4050](https://github.com/mitchou10/Maboulangerie/commit/f1e4050888bb53ca4fc85e4cb74c895be86db103))
* **worker:** a real OCR with PaddleOCR models on ONNX Runtime ([eb482b5](https://github.com/mitchou10/Maboulangerie/commit/eb482b500a539841894cf536c3904d3bb0ac336a))


### Bug Fixes

* **worker:** keep the boxes of the OCR between 0 and 1 ([bc6f099](https://github.com/mitchou10/Maboulangerie/commit/bc6f09922cd33b0b6ac381adf51016220faf61de))


### Code Refactoring

* **worker:** the OCR returns the image key and its boxes ([c8ce8ad](https://github.com/mitchou10/Maboulangerie/commit/c8ce8ad44349b6171732fd149c38b8ca16d32d47))


### Dependencies

* **compose:** the OCR worker uses the development RustFS by default ([5628ae8](https://github.com/mitchou10/Maboulangerie/commit/5628ae82795a0cc8827a5ff334f16a2b99a31fb6))

## [0.6.0](https://github.com/mitchou10/Maboulangerie/compare/v0.5.0...v0.6.0) (2026-12-03)


### Features

* **chart:** deploy the pages worker ([38f9c58](https://github.com/mitchou10/Maboulangerie/commit/38f9c58221e6448a71c5b77de7262f5a21619399))
* **worker:** pages worker rendering documents as JPEG ([811cfe2](https://github.com/mitchou10/Maboulangerie/commit/811cfe232388b116c800896f0e28d1e788d08132))


### Bug Fixes

* **ci:** add the pages worker jobs without breaking the worker-ocr ones ([9d6beaa](https://github.com/mitchou10/Maboulangerie/commit/9d6beaa0f88b1ed12625738f647857d39c8be61d))


### Code Refactoring

* **worker:** run the pages worker with Celery ([81572e3](https://github.com/mitchou10/Maboulangerie/commit/81572e3dae8128a229fd468e1e617021936057fe))

## [0.5.0](https://github.com/mitchou10/Maboulangerie/compare/v0.4.1...v0.5.0) (2026-12-02)


### Features

* **backend:** service types, celery or simple (a broker queue) ([8792e0d](https://github.com/mitchou10/Maboulangerie/commit/8792e0d0d6655e1fd93a0fcf7041c180b0d0ae8b))
* **frontend:** show the type of a service ([e0bbab9](https://github.com/mitchou10/Maboulangerie/commit/e0bbab9d19c4c62f96be17495014403c99922d66))
* **sdk:** simple workers that consume a broker queue ([bc51014](https://github.com/mitchou10/Maboulangerie/commit/bc510141711cc1ec0e1a295972af4215efb97619))

## [0.4.1](https://github.com/mitchou10/Maboulangerie/compare/v0.4.0...v0.4.1) (2026-12-02)


### Bug Fixes

* **ci:** drop the component of the root release package ([7115cab](https://github.com/mitchou10/Maboulangerie/commit/7115cabbf3a39abd494160f15020a7b7258ab559))

## [0.4.0](https://github.com/mitchou10/Maboulangerie/compare/v0.3.0...v0.4.0) (2026-12-02)


### Features

* **chart:** add the maboulangerie helm chart, linted and released by the CI ([abe268b](https://github.com/mitchou10/Maboulangerie/commit/abe268b62866aecfd1ce080f3a819617a98509e3))

## [0.3.0](https://github.com/mitchou10/Maboulangerie/compare/v0.2.0...v0.3.0) (2026-12-02)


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
* run tasks on services, with progress, logs and encrypted data ([b361794](https://github.com/mitchou10/Maboulangerie/commit/b361794843333b089b0d786ab8e6da4d9dde44ad))
* **sdk:** add maboulangerie-sdk so workers register and send heartbeats ([beddcd6](https://github.com/mitchou10/Maboulangerie/commit/beddcd6dfead8c782c9e273216841d72eee5eae6))
* services declare their input and output as JSON Schema ([3e24fc1](https://github.com/mitchou10/Maboulangerie/commit/3e24fc116dcaedd5ba705643d8212bef7c81e856))
* **worker-ocr:** fail on an unreadable document to simulate errors ([1913532](https://github.com/mitchou10/Maboulangerie/commit/19135324de93639a49d7e0b8f5913e0a91aab2ed))
* **worker:** register the OCR worker with the backend and build it with the SDK ([1ba86e1](https://github.com/mitchou10/Maboulangerie/commit/1ba86e110816e0b17db34efc437e460b91f3abd6))
* workers declare the tasks of their service, each with its own contract ([b6ca7cf](https://github.com/mitchou10/Maboulangerie/commit/b6ca7cfd27ba64648aa75e184f3359e0e6f1a0a2))


### Bug Fixes

* **frontend:** pin the footer to the bottom of the viewport ([359beba](https://github.com/mitchou10/Maboulangerie/commit/359beba4e98698719af348b8bb50aa1bff860144))
* no seeded service, a worker service in compose, clearer wrong-key error ([5dc95f4](https://github.com/mitchou10/Maboulangerie/commit/5dc95f4811ff5208bec0f75c1d453fe4579771b4))


### Code Refactoring

* **frontend:** extract CreateGroupForm into its own component ([1edb92e](https://github.com/mitchou10/Maboulangerie/commit/1edb92ebf9b3e65416d4bd622c60a33039c29040))

## [0.3.0-rc.1](https://github.com/mitchou10/Maboulangerie/compare/v0.3.0-rc...v0.3.0-rc.1) (2026-12-02)


### Features

* add API keys for people and groups, and one queue per service ([8ef7736](https://github.com/mitchou10/Maboulangerie/commit/8ef773644cb208cfbf9108d2425eae613926116e))
* **backend:** add a services registry with worker keys and group access ([2f4ec4a](https://github.com/mitchou10/Maboulangerie/commit/2f4ec4ae71033c13e33fe34810acfb54bdab467d))
* **backend:** add group rate limits and paginate group lists ([2ee692e](https://github.com/mitchou10/Maboulangerie/commit/2ee692e37cb50139f12f865abe3c19d6d9ecb750))
* **backend:** tasks dashboard stats, and scope/task_name filters on the task list ([41b0d9d](https://github.com/mitchou10/Maboulangerie/commit/41b0d9d31098e63172702d909d2aca42c709586e))
* **frontend:** add services and worker keys pages ([4a74008](https://github.com/mitchou10/Maboulangerie/commit/4a740087642ec3e6811273339be57afed08bc82a))
* **frontend:** available tasks of a service as paginated cards with a curl example ([33f1361](https://github.com/mitchou10/Maboulangerie/commit/33f1361e193677c1de652c1e90f5a7cb3d402d21))
* **frontend:** paginated task runs and their logs in the service modal ([1d75752](https://github.com/mitchou10/Maboulangerie/commit/1d757522073de799b86fc31e70b6cbe4458ccf70))
* **frontend:** show groups as paginated cards with a members modal ([d7eb3ca](https://github.com/mitchou10/Maboulangerie/commit/d7eb3ca10e2b67e960ccea18646420b801742b82))
* **frontend:** show tasks as paginated cards with a detail window ([9a960a1](https://github.com/mitchou10/Maboulangerie/commit/9a960a13187927f1484c5b6e37c802c0eb9d7fb5))
* **frontend:** tasks dashboard with usage, durations and errors per task and service ([e2191e9](https://github.com/mitchou10/Maboulangerie/commit/e2191e9df3b0c00829b2f0008e30d4c8a2f0ef42))
* run tasks on services, with progress, logs and encrypted data ([6fc8fbd](https://github.com/mitchou10/Maboulangerie/commit/6fc8fbdb3b7b40cbc1f2d3481664b0b72808d866))
* **sdk:** add maboulangerie-sdk so workers register and send heartbeats ([1d86582](https://github.com/mitchou10/Maboulangerie/commit/1d865822f74a216845c6891561726aa028e10f62))
* services declare their input and output as JSON Schema ([1ff332d](https://github.com/mitchou10/Maboulangerie/commit/1ff332dd86a1761d1692c0496d2d9e60fd7d4851))
* **worker-ocr:** fail on an unreadable document to simulate errors ([4571257](https://github.com/mitchou10/Maboulangerie/commit/457125751bea50ef053ddc1a3629bf5900058e39))
* **worker:** register the OCR worker with the backend and build it with the SDK ([4eefab8](https://github.com/mitchou10/Maboulangerie/commit/4eefab87efae9feadadbdd8ae085f39a0054fa52))
* workers declare the tasks of their service, each with its own contract ([c92e27a](https://github.com/mitchou10/Maboulangerie/commit/c92e27a62f3ab1bc8d8a35175511199596600ee0))


### Bug Fixes

* no seeded service, a worker service in compose, clearer wrong-key error ([3c34152](https://github.com/mitchou10/Maboulangerie/commit/3c34152d60b27c2ebe4ca4d3fe53e45c6861eb9e))

## [0.3.0-rc](https://github.com/mitchou10/Maboulangerie/compare/v0.2.0...v0.3.0-rc) (2026-12-02)


### Features

* **backend:** add endpoint to list the caller's own groups ([97a7cc5](https://github.com/mitchou10/Maboulangerie/commit/97a7cc5cd5f5c802b347b3d9be1dc4155a218d4b))
* **backend:** add group and membership management routes ([7319b67](https://github.com/mitchou10/Maboulangerie/commit/7319b67f3a5b8b7537470c68bed22c3ca80f13e4))
* **backend:** add postgres data model for groups ([6be9a97](https://github.com/mitchou10/Maboulangerie/commit/6be9a977596e198cb5135c379e760e5317d65a68))
* **backend:** add role to group membership ([5a6be0d](https://github.com/mitchou10/Maboulangerie/commit/5a6be0d1b1ea01ce575320401232dbdbdb89920c))
* **backend:** wire postgres service into compose and CI ([b9b8abb](https://github.com/mitchou10/Maboulangerie/commit/b9b8abb1bc3ce9c83fd554c959de4b7b1392d3e1))
* **frontend:** add app shell with a sidebar and profile menu ([bfbfaa4](https://github.com/mitchou10/Maboulangerie/commit/bfbfaa4008dc49457cb125229b93bd74736b0973))
* **frontend:** add Groupes and Administration pages ([f65d31d](https://github.com/mitchou10/Maboulangerie/commit/f65d31dc16e7883f9e3374e75416f75281e1a472))
* **frontend:** add vue-router and a groups composable ([fe4ec00](https://github.com/mitchou10/Maboulangerie/commit/fe4ec00b6c3e156d3c91eb57ba1eeb6ce06f7865))
* **frontend:** make administration sections routed tabs ([a0fef8e](https://github.com/mitchou10/Maboulangerie/commit/a0fef8e27e06129bfbca8f1b9081fa98c8e6979a))


### Bug Fixes

* **frontend:** pin the footer to the bottom of the viewport ([052bc93](https://github.com/mitchou10/Maboulangerie/commit/052bc93856c61001f844142a79c09c4a73758e93))


### Code Refactoring

* **frontend:** extract CreateGroupForm into its own component ([f6ca781](https://github.com/mitchou10/Maboulangerie/commit/f6ca7817f50d6d188ad644419789ade35514f69d))

## [0.2.0](https://github.com/mitchou10/Maboulangerie/compare/v0.1.2...v0.2.0) (2026-12-02)


### Features

* add a public GET /api/services endpoint ([2231473](https://github.com/mitchou10/Maboulangerie/commit/2231473dec7d59bf327e6c52a1ed5a3e82a03e5b))
* add docker-compose for local dev (frontend, backend, redis, keycloak) ([9f36e8d](https://github.com/mitchou10/Maboulangerie/commit/9f36e8d21863e8e983485644a5f1b0aeb154760b))
* add Keycloak BFF authentication to the backend ([6f26a5f](https://github.com/mitchou10/Maboulangerie/commit/6f26a5fbb4849152cfc9b12b5dfdd2c92db7e5fa))
* expose the backend version on /health ([85f8ebf](https://github.com/mitchou10/Maboulangerie/commit/85f8ebf5a88a3ae97ca16fdba9bbcd58c54ddef6))
* show frontend/backend versions and status in the footer ([d295a85](https://github.com/mitchou10/Maboulangerie/commit/d295a85b739f29516af5874f8314465980ba87bd))
* show the service catalogue on the landing page ([ac48d31](https://github.com/mitchou10/Maboulangerie/commit/ac48d3192c93a750ddd739167e42483571097ed0))
* wire the frontend to the BFF session (login/logout) ([8c706d3](https://github.com/mitchou10/Maboulangerie/commit/8c706d3e9e5a99c5784f88d319ffa6c739c1d181))


### Code Refactoring

* move /health to its own router with a Pydantic schema ([3c73395](https://github.com/mitchou10/Maboulangerie/commit/3c73395af9ce29d086489ebdc9450983874476ce))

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
