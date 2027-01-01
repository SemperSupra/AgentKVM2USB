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

    def test_documented_routes_match_the_package(self):
        root = Path(__file__).parent
        package = json.loads((root / ".package-foundry/package.json").read_text(encoding="utf-8"))
        guidance = (root / "PACKAGING.md").read_text(encoding="utf-8")
        routes = guidance.split("## Package Foundry integration", 1)[1]
        rows = [line.strip("|").split("|") for line in routes.splitlines() if line.startswith("|")]
        documented = [(route.strip(), status.strip()) for route, status in rows[2:]]
        expected = []
        if package["release"]["discoveryOnly"]:
            expected.append(("Latest release", "Discovery only"))
        targets = package["targets"]
        for client in ("Scoop", "Chocolatey"):
            target = targets[client.lower()]
            if target["enabled"] and target["requiresDependencyBootstrap"]:
                expected.append((client, "Candidate with dependency bootstrap"))
        if targets["wingetLocal"]["enabled"] is False:
            expected.append(("Local WinGet", "Disabled"))
        if targets["wingetOfficial"] is False:
            expected.append(("Official WinGet", "Disabled"))
        self.assertEqual(documented, expected)
