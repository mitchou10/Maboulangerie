# Changelog

## [0.4.0](https://github.com/mitchou10/Maboulangerie/compare/worker-ocr-v0.3.1...worker-ocr-v0.4.0) (2026-12-06)


### Features

* **sdk:** measure the energy and the CO2 of each task, and tell the hardware ([77d124b](https://github.com/mitchou10/Maboulangerie/commit/77d124be41bd0837dae239f081b9f0a6e352c12b)), closes [#62](https://github.com/mitchou10/Maboulangerie/issues/62)

## [0.3.1](https://github.com/mitchou10/Maboulangerie/compare/worker-ocr-v0.3.0...worker-ocr-v0.3.1) (2026-12-03)


### Bug Fixes

* **worker:** keep the OCR image on Python 3.14 ([1e3572f](https://github.com/mitchou10/Maboulangerie/commit/1e3572f7acab1f073beacb05405924c8a436bfaf))

## [0.3.0](https://github.com/mitchou10/Maboulangerie/compare/worker-ocr-v0.2.0...worker-ocr-v0.3.0) (2026-12-03)


### Features

* **worker:** a real OCR with PaddleOCR models on ONNX Runtime ([eb482b5](https://github.com/mitchou10/Maboulangerie/commit/eb482b500a539841894cf536c3904d3bb0ac336a))


### Bug Fixes

* **worker:** keep the boxes of the OCR between 0 and 1 ([bc6f099](https://github.com/mitchou10/Maboulangerie/commit/bc6f09922cd33b0b6ac381adf51016220faf61de))


### Code Refactoring

* **worker:** the OCR returns the image key and its boxes ([c8ce8ad](https://github.com/mitchou10/Maboulangerie/commit/c8ce8ad44349b6171732fd149c38b8ca16d32d47))

## [0.2.0](https://github.com/mitchou10/Maboulangerie/compare/worker-ocr-v0.1.0...worker-ocr-v0.2.0) (2026-12-02)


### Features

* add API keys for people and groups, and one queue per service ([56ebb4c](https://github.com/mitchou10/Maboulangerie/commit/56ebb4ce352cd52b06c625f5441d127065d886ea))
* **backend:** add a services registry with worker keys and group access ([0453fcb](https://github.com/mitchou10/Maboulangerie/commit/0453fcbb357d9f6874301be8b8884ac9a524c898))
* run tasks on services, with progress, logs and encrypted data ([b361794](https://github.com/mitchou10/Maboulangerie/commit/b361794843333b089b0d786ab8e6da4d9dde44ad))
* **worker-ocr:** fail on an unreadable document to simulate errors ([1913532](https://github.com/mitchou10/Maboulangerie/commit/19135324de93639a49d7e0b8f5913e0a91aab2ed))
* **worker:** register the OCR worker with the backend and build it with the SDK ([1ba86e1](https://github.com/mitchou10/Maboulangerie/commit/1ba86e110816e0b17db34efc437e460b91f3abd6))
* workers declare the tasks of their service, each with its own contract ([b6ca7cf](https://github.com/mitchou10/Maboulangerie/commit/b6ca7cfd27ba64648aa75e184f3359e0e6f1a0a2))

## [0.2.0-rc](https://github.com/mitchou10/Maboulangerie/compare/worker-ocr-v0.1.0...worker-ocr-v0.2.0-rc) (2026-12-02)


### Features

* add API keys for people and groups, and one queue per service ([8ef7736](https://github.com/mitchou10/Maboulangerie/commit/8ef773644cb208cfbf9108d2425eae613926116e))
* **backend:** add a services registry with worker keys and group access ([2f4ec4a](https://github.com/mitchou10/Maboulangerie/commit/2f4ec4ae71033c13e33fe34810acfb54bdab467d))
* run tasks on services, with progress, logs and encrypted data ([6fc8fbd](https://github.com/mitchou10/Maboulangerie/commit/6fc8fbdb3b7b40cbc1f2d3481664b0b72808d866))
* **worker-ocr:** fail on an unreadable document to simulate errors ([4571257](https://github.com/mitchou10/Maboulangerie/commit/457125751bea50ef053ddc1a3629bf5900058e39))
* **worker:** register the OCR worker with the backend and build it with the SDK ([4eefab8](https://github.com/mitchou10/Maboulangerie/commit/4eefab87efae9feadadbdd8ae085f39a0054fa52))
* workers declare the tasks of their service, each with its own contract ([c92e27a](https://github.com/mitchou10/Maboulangerie/commit/c92e27a62f3ab1bc8d8a35175511199596600ee0))

## 0.1.0 (2026-12-02)


### Features

* set up CI/CD and per-service releases for frontend, backend and worker/ocr ([b65e774](https://github.com/mitchou10/Maboulangerie/commit/b65e7741380112ca75b4acc7a7704bd7462d7c39))
