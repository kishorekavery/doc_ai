import os
from typing import Optional
from urllib.parse import urlparse

import boto3

from src.config.log import get_logger
from src.config.settings import AWS_ACCESS_KEY, AWS_SECRET_KEY, AWS_S3_REGION

logger = get_logger(__name__)


def s3client():
    if not all([AWS_ACCESS_KEY, AWS_SECRET_KEY, AWS_S3_REGION]):
        raise EnvironmentError("Missing one or more AWS environment variables: AWS_ACCESS_KEY, AWS_SECRET_KEY, AWS_S3_REGION")
    logger.info("Initializing S3 client")
    session = boto3.Session(
        aws_access_key_id=AWS_ACCESS_KEY,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name=AWS_S3_REGION,
        aws_session_token=None  # Explicitly no token
    )
    return session.client("s3")


class S3DocumentStore:
    """S3-backed access to source documents and locally cached chunk images."""

    TEMP_IMAGE_DIR = "/tmp/chatbot_images"

    def __init__(self, client=None):
        self.client = client or s3client()
        os.makedirs(self.TEMP_IMAGE_DIR, exist_ok=True)

    def get_docs(self, bucket: str, prefix: str, expires: int = 3600):
        """Fetch documents from S3 and return named hyperlinks."""
        try:
            response = self.client.list_objects_v2(Bucket=bucket, Prefix=prefix)

            if "Contents" not in response:
                return []

            docs = []
            for obj in response["Contents"]:
                key = obj["Key"]

                # skip folders
                if key.endswith("/"):
                    continue

                url = self.client.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": bucket, "Key": key},
                    ExpiresIn=expires,
                )

                name = key.split("/")[-1]

                docs.append({
                    "name": name,
                    "path": key,
                    "url": url,
                    "html_link": f'<a href="{url}">{name}</a>',
                    "markdown_link": f'[{name}]({url})'
                })

            return docs

        except Exception as e:
            logger.error(f"S3 download failed: {e}")
            return []

    def download_image(self, s3_uri: str) -> Optional[str]:
        """Download an s3:// image to a local temp path, reusing a cached copy."""
        try:
            parsed = urlparse(s3_uri)
            bucket = parsed.netloc
            key = parsed.path.lstrip("/")

            if not bucket or not key:
                return None

            local_path = os.path.join(self.TEMP_IMAGE_DIR, os.path.basename(key))

            if not os.path.exists(local_path):
                self.client.download_file(bucket, key, local_path)

            return local_path

        except Exception as e:
            logger.error(f"S3 download failed: {e}")
            return None
