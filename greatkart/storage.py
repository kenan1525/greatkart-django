"""S3 media storage: public product/category/slider images, private B2B uploads.

No model or migration changes are needed: the split is decided by the file's
key prefix, so existing FileFields (b2b/rfq/..., b2b/documents/...) become
private automatically and are served through short-lived signed URLs.
"""
from urllib.parse import quote

from django.conf import settings
from storages.backends.s3boto3 import S3Boto3Storage
from storages.utils import clean_name


class MediaS3Storage(S3Boto3Storage):
    # Signed URLs by default; public prefixes get a plain URL (needs a bucket policy, see docs).
    querystring_auth = True

    @property
    def private_prefixes(self):
        return tuple(getattr(settings, "AWS_PRIVATE_PREFIXES", ("b2b/",)))

    def is_private(self, name):
        return clean_name(name).lstrip("/").startswith(self.private_prefixes)

    def url(self, name, parameters=None, expire=None, http_method=None):
        if self.is_private(name):
            return super().url(name, parameters=parameters, expire=expire, http_method=http_method)
        key = self._normalize_name(clean_name(name))
        return f"https://{self.bucket_name}.s3.{self.region_name}.amazonaws.com/{quote(key, safe='/')}"
