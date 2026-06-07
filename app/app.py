"""
CSV Processor Web Application
-----------------------------
A small Flask application that:
  * provides a UI to upload CSV files (same format as soh.csv)
  * parses/processes the CSV and prints the content of the lines to the browser
  * uploads the processed file to an S3 bucket
  * lists previously processed files (read back from S3)

Configuration is supplied entirely through environment variables so that it can
be driven by Ansible (ConfigMap/Secret) inside Kubernetes.
"""

import csv
import io
import os
import datetime

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "change-me-in-prod")

# ---------------------------------------------------------------------------
# Configuration (injected by Ansible -> ConfigMap / Secret)
# ---------------------------------------------------------------------------
S3_BUCKET = os.environ.get("S3_BUCKET", "")
S3_PREFIX = os.environ.get("S3_PREFIX", "processed/")
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
# Optional custom endpoint (handy for local testing with MinIO/LocalStack)
S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL") or None
MAX_PREVIEW_ROWS = int(os.environ.get("MAX_PREVIEW_ROWS", "1000"))

ALLOWED_EXTENSIONS = {"csv"}


def _s3_client():
    """Build an S3 client from environment configuration."""
    return boto3.client(
        "s3",
        region_name=AWS_REGION,
        endpoint_url=S3_ENDPOINT_URL,
    )


def _allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _parse_csv(raw_bytes: bytes):
    """Parse CSV bytes into a list of rows (lists of strings)."""
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    rows = []
    for i, row in enumerate(reader):
        if i >= MAX_PREVIEW_ROWS:
            break
        rows.append(row)
    return rows


def _upload_to_s3(key: str, data: bytes) -> None:
    """Upload object to S3. Glacier transition is handled by the bucket
    lifecycle policy (configured in infra/terraform or via the AWS console),
    so we simply put the object using the STANDARD storage class."""
    if not S3_BUCKET:
        raise RuntimeError("S3_BUCKET is not configured")
    client = _s3_client()
    client.put_object(
        Bucket=S3_BUCKET,
        Key=key,
        Body=data,
        ContentType="text/csv",
    )


def _list_processed():
    """Return a list of previously processed files from S3."""
    if not S3_BUCKET:
        return []
    client = _s3_client()
    try:
        resp = client.list_objects_v2(Bucket=S3_BUCKET, Prefix=S3_PREFIX)
    except (BotoCoreError, ClientError) as exc:
        app.logger.warning("Could not list S3 objects: %s", exc)
        return []

    items = []
    for obj in resp.get("Contents", []):
        if obj["Key"].endswith("/"):
            continue
        items.append(
            {
                "key": obj["Key"],
                "name": obj["Key"].rsplit("/", 1)[-1],
                "size": obj["Size"],
                "last_modified": obj["LastModified"].strftime("%Y-%m-%d %H:%M:%S"),
                "storage_class": obj.get("StorageClass", "STANDARD"),
            }
        )
    items.sort(key=lambda x: x["last_modified"], reverse=True)
    return items


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html", processed=_list_processed())


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        flash("No file part in the request", "error")
        return redirect(url_for("index"))

    file = request.files["file"]
    if file.filename == "":
        flash("No file selected", "error")
        return redirect(url_for("index"))

    if not _allowed_file(file.filename):
        flash("Only .csv files are allowed", "error")
        return redirect(url_for("index"))

    filename = secure_filename(file.filename)
    raw = file.read()
    rows = _parse_csv(raw)

    # Upload to S3 with a timestamped key so we keep history.
    timestamp = datetime.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    key = f"{S3_PREFIX}{timestamp}-{filename}"

    upload_ok = True
    upload_msg = ""
    try:
        _upload_to_s3(key, raw)
    except Exception as exc:  # noqa: BLE001 - surface any S3 error in UI
        upload_ok = False
        upload_msg = str(exc)
        app.logger.error("S3 upload failed: %s", exc)

    return render_template(
        "result.html",
        filename=filename,
        rows=rows,
        row_count=len(rows),
        s3_key=key if upload_ok else None,
        s3_bucket=S3_BUCKET,
        upload_ok=upload_ok,
        upload_msg=upload_msg,
    )


@app.route("/healthz")
def healthz():
    return {"status": "ok"}, 200


@app.route("/readyz")
def readyz():
    return {"status": "ready"}, 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)
