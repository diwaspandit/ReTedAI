import os
import unittest
from unittest import mock

import load_seed


class SeedLoaderTests(unittest.TestCase):
    def test_post_sends_bearer_token(self):
        class Response:
            status = 201

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return b'{"id":"case-id"}'

        with mock.patch.object(load_seed.request, "urlopen", return_value=Response()) as urlopen:
            result = load_seed.post(
                "http://case/cases",
                {"title": "Seed case"},
                "test-access-token",
            )

        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer test-access-token")
        self.assertEqual(result, {"id": "case-id"})

    def test_main_requires_admin_access_token(self):
        with mock.patch.dict(os.environ, {"SEED_ACCESS_TOKEN": ""}):
            with self.assertRaisesRegex(RuntimeError, "admin role"):
                load_seed.main()

    def test_main_passes_access_token_to_every_seed_request(self):
        requests = []

        def fake_post(url, payload, access_token):
            requests.append((url, payload, access_token))
            return {"id": "case-id"}

        with (
            mock.patch.dict(os.environ, {"SEED_ACCESS_TOKEN": "test-access-token"}),
            mock.patch.object(load_seed, "post", side_effect=fake_post),
            mock.patch("builtins.print"),
        ):
            load_seed.main()

        self.assertTrue(requests)
        self.assertTrue(all(token == "test-access-token" for _, _, token in requests))


if __name__ == "__main__":
    unittest.main()
