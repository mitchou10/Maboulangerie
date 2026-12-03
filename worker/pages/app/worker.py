"""Maboulangerie pages worker entry point.

A "simple" worker (a consumer of a RabbitMQ queue, see sdk/README.md): a task takes the S3 key of a
document and renders each page as a JPEG next to it, with LiteParse.

Environment: S3_BUCKET (required), S3_ENDPOINT_URL (for MinIO and the like) and the usual AWS
credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION), plus the SDK's own
MABOULANGERIE_URL, MABOULANGERIE_API_KEY and MABOULANGERIE_BROKER_URL.
"""

import os

import boto3
from maboulangerie_sdk import TaskContext
from maboulangerie_sdk.simple import SimpleWorker

from app.pages import INPUT_SCHEMA, OUTPUT_SCHEMA, PARAMS_SCHEMA, render_pages

worker = SimpleWorker(
    service="Pages",
    queue="pages",
    description="Rend les pages d'un document en images JPEG.",
    version=os.environ.get("WORKER_VERSION", ""),
)


def s3_client():
    return boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None)


@worker.task(
    "pages",
    description="Renders each page of a document as a JPEG, in a `pages` folder next to it.",
    input_schema=INPUT_SCHEMA,
    params_schema=PARAMS_SCHEMA,
    output_schema=OUTPUT_SCHEMA,
)
def pages(task: TaskContext) -> dict:
    bucket = os.environ["S3_BUCKET"]
    s3_key = task.input["s3_key"]
    dpi = task.params.get("dpi", 150)
    task.info(f"Rendering {s3_key} ({dpi} dpi)")

    def on_page(page: int, total: int) -> None:
        task.progress(page, total, f"Page {page}/{total}")

    result = render_pages(s3_client(), bucket, s3_key, dpi=dpi, on_page=on_page)
    task.info(f"Done: {len(result['pages'])} page(s)")
    return result


if __name__ == "__main__":
    worker.run()
