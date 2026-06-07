import io, os
os.environ["S3_BUCKET"] = "test-bucket"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_ACCESS_KEY_ID"] = "testing"
os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"

import boto3
from moto import mock_aws

@mock_aws
def run():
    boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="test-bucket")
    import app
    c = app.app.test_client()
    data = b'"211627629","Purple Safi Kaftan","4900.0000"\n"211627628","Multi Gilet","4900.0000"\n'
    resp = c.post("/upload", data={"file": (io.BytesIO(data), "soh.csv")}, content_type="multipart/form-data")
    body = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "Uploaded to S3" in body, "upload success not shown"
    assert "211627629" in body, "row content not shown"
    idx = c.get("/").get_data(as_text=True)
    assert "soh.csv" in idx, "processed file not listed"
    print("PASS: upload to S3, line content displayed, and file listed in history")

run()
