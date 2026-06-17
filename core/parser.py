"""
BAFT - Artifact Parser
Dispatches collected files to the appropriate browser-specific parser.
"""

from browsers.firefox import FirefoxParser
from browsers.chromium import ChromiumParser
from browsers.edge import EdgeParser


class ArtifactParser:
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self._firefox  = FirefoxParser(verbose=verbose)
        self._chromium = ChromiumParser(verbose=verbose)
        self._edge     = EdgeParser(verbose=verbose)

    def parse(self, browser: str, artifact_paths: dict) -> dict:
        """
        browser: "firefox" (or "firefox-esr", "firefox-2", ... for multiple
                  profiles) | "chrome" | "brave" | "edge"
        artifact_paths: {artifact_name: file_path}
        Returns: {artifact_type: [records]}
        """
        if browser.startswith("firefox"):
            return self._firefox.parse(artifact_paths)
        elif browser in ("chrome", "brave", "chromium"):
            return self._chromium.parse(artifact_paths)
        elif browser == "edge":
            return self._edge.parse(artifact_paths)
        else:
            return {}
