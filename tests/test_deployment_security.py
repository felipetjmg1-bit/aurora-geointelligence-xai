import unittest

from aurora_geointelligence.deployment_security import resolve_deployment_auth


class DeploymentSecurityTests(unittest.TestCase):
    def test_defaults_to_localhost_without_auth(self):
        self.assertEqual(resolve_deployment_auth({}), ("127.0.0.1", None))

    def test_loopback_addresses_do_not_require_auth(self):
        for address in ("localhost", "127.0.0.1", "::1", "[::1]"):
            with self.subTest(address=address):
                self.assertEqual(resolve_deployment_auth({"AURORA_SERVER_NAME": address}), (address, None))

    def test_localhost_can_use_auth(self):
        self.assertEqual(
            resolve_deployment_auth({
                "AURORA_SERVER_NAME": "127.0.0.1",
                "AURORA_AUTH_USERNAME": "operator",
                "AURORA_AUTH_PASSWORD": "strong-secret",
            }),
            ("127.0.0.1", ("operator", "strong-secret")),
        )

    def test_all_non_loopback_binds_require_auth(self):
        for address in ("0.0.0.0", "::", "[::]", "*", "192.168.1.10", "203.0.113.5", "example.org"):
            with self.subTest(address=address), self.assertRaises(ValueError):
                resolve_deployment_auth({"AURORA_SERVER_NAME": address})

    def test_non_loopback_bind_accepts_both_credentials(self):
        self.assertEqual(
            resolve_deployment_auth({
                "AURORA_SERVER_NAME": "0.0.0.0",
                "AURORA_AUTH_USERNAME": "operator",
                "AURORA_AUTH_PASSWORD": "strong-secret",
            }),
            ("0.0.0.0", ("operator", "strong-secret")),
        )

    def test_partial_credentials_are_rejected(self):
        with self.assertRaises(ValueError):
            resolve_deployment_auth({"AURORA_AUTH_USERNAME": "operator"})
        with self.assertRaises(ValueError):
            resolve_deployment_auth({"AURORA_AUTH_PASSWORD": "secret"})

    def test_empty_password_is_rejected(self):
        with self.assertRaises(ValueError):
            resolve_deployment_auth({
                "AURORA_AUTH_USERNAME": "operator",
                "AURORA_AUTH_PASSWORD": "   ",
            })

    def test_public_share_environment_flag_is_rejected(self):
        for value in ("1", "true", "yes", "on"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                resolve_deployment_auth({"GRADIO_SHARE": value})

    def test_empty_bind_address_is_rejected(self):
        with self.assertRaises(ValueError):
            resolve_deployment_auth({"AURORA_SERVER_NAME": "  "})


if __name__ == "__main__":
    unittest.main()
