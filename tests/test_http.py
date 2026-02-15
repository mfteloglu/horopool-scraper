import ssl
import unittest
from urllib.error import URLError

from horopool_scraper.http import _is_cert_verification_error


class HttpTests(unittest.TestCase):
    def test_detects_ssl_cert_verification_error(self) -> None:
        err = URLError(ssl.SSLCertVerificationError("cert failed"))
        self.assertTrue(_is_cert_verification_error(err))

    def test_ignores_non_ssl_url_error(self) -> None:
        err = URLError("temporary dns failure")
        self.assertFalse(_is_cert_verification_error(err))


if __name__ == "__main__":
    unittest.main()
