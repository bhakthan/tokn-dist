import unittest

from check_release_links import violations


class ReleaseLinksTest(unittest.TestCase):
    def test_rejects_expiring_release_pages_and_assets(self):
        for path in ["tag/v0.3.100", "download/v0.3.100/tokn_linux_amd64"]:
            with self.subTest(path=path):
                self.assertEqual(violations("Install:\nhttps://github.com/bhakthan/tokn-dist/releases/" + path), [2])

    def test_rejects_pinned_api_and_cli_examples(self):
        self.assertEqual(violations("gh api repos/bhakthan/tokn-dist/releases/tags/v0.3.100"), [1])
        self.assertEqual(violations("gh release download v0.3.100 --repo bhakthan/tokn-dist"), [1])
        self.assertEqual(violations("gh release view v0.3.100 --repo bhakthan/tokn-dist"), [1])
        self.assertEqual(violations("gh release download --repo bhakthan/tokn-dist v0.3.100"), [1])

    def test_keeps_minimum_versions_and_review_metadata(self):
        self.assertEqual(violations("Requires TOKN v0.3.100 or newer.\nReviewed at v0.3.100."), [])

    def test_accepts_latest_downloads_and_unrelated_pins(self):
        self.assertEqual(violations("""
https://github.com/bhakthan/tokn-dist/releases/latest
https://github.com/bhakthan/tokn-dist/releases/latest/download/tokn_windows_amd64.exe
gh release download --repo bhakthan/tokn-dist --pattern "SHA256SUMS*"
gh api repos/bhakthan/tokn-dist/releases/latest
https://github.com/NVIDIA/OpenShell/releases/tag/v1.0.0
gh release view v1.0.0 --repo NVIDIA/OpenShell
"""), [])


if __name__ == "__main__":
    unittest.main()
