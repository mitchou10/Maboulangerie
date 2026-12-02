# Changelog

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
