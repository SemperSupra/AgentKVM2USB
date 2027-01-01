"""Offline checks for the declared portable delivery routes."""
import json
from pathlib import Path
import unittest


class PortableRouting(unittest.TestCase):
    def test_command_launcher_is_not_a_winget_executable(self):
        path = Path(__file__).parent / ".package-foundry" / "package.json"
        package = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(package["artifact"]["entryPoint"], "Run-AgentKVM2USB.cmd")
        self.assertIs(package["targets"]["wingetLocal"]["enabled"], False)
        self.assertIs(package["targets"]["wingetOfficial"], False)
        self.assertIs(package["release"]["discoveryOnly"], True)
        self.assertFalse(any(package["publication"].values()))
        for client in ("scoop", "chocolatey"):
            self.assertIs(package["targets"][client]["requiresDependencyBootstrap"], True)
