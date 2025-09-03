import os
import boto3
import dotenv
dotenv.load_dotenv()

_s3 = boto3.client('s3')
_BUCKET = os.getenv('S3_BUCKET')
print(f"[s3_upload] module loaded (bucket={_BUCKET})")

async def s3_put(key: str, content: bytes) -> None:
    if not _BUCKET:
        raise RuntimeError('S3_BUCKET env var not set')
    print(f"[s3_upload] putting s3://{_BUCKET}/{key} ({len(content)} bytes)")
    _s3.put_object(Bucket=_BUCKET, Key=key, Body=content)
