"""Celery integration: start the agent when the worker is ready, stop it when it shuts down.

    from maboulangerie_sdk.celery import attach_from_env

    app = Celery(...)
    attach_from_env(app, version="1.0.0")

Needs the ``celery`` extra (``pip install maboulangerie-sdk[celery]``).
"""

import logging
import os

from celery import Celery
from celery.signals import worker_ready, worker_shutdown

from maboulangerie_sdk.agent import API_KEY_ENV, QUEUE_ENV, URL_ENV, ServiceAgent

logger = logging.getLogger("maboulangerie_sdk")


def attach(app: Celery, agent: ServiceAgent) -> ServiceAgent:
    """Ties the agent to the worker's lifecycle (only for ``app``'s own worker)."""

    def on_ready(sender=None, **_):
        if sender is None or getattr(sender, "app", app) is app:
            agent.start()

    def on_shutdown(sender=None, **_):
        agent.stop()

    # weak=False: these are closures nobody else references.
    worker_ready.connect(on_ready, weak=False)
    worker_shutdown.connect(on_shutdown, weak=False)
    return agent


def attach_from_env(app: Celery, **agent_options) -> ServiceAgent | None:
    """Like `attach`, configured from the environment. Does nothing (returns None) when
    MABOULANGERIE_URL / MABOULANGERIE_API_KEY are not set, so a worker still runs on its own, in
    development or in tests. The service name is `agent_options["service"]` or
    MABOULANGERIE_SERVICE; the queue is `agent_options["queue"]`, MABOULANGERIE_QUEUE, or else the
    worker's default queue (`task_default_queue`)."""
    if not os.environ.get(URL_ENV) or not os.environ.get(API_KEY_ENV):
        logger.info(
            "%s / %s not set: not reporting to the Maboulangerie backend", URL_ENV, API_KEY_ENV
        )
        return None
    if not agent_options.get("queue") and not os.environ.get(QUEUE_ENV):
        agent_options["queue"] = app.conf.task_default_queue
    return attach(app, ServiceAgent(**agent_options))
