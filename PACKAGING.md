# Windows Packaging and Release

AgentKVM2USB is currently a loose Python SDK and GUI with hardware-sensitive UVC,
HID, OpenCV, PySide6, and Windows DirectShow dependencies. The public artifact is
therefore a portable ZIP rather than a frozen executable. This keeps the hardware
access path visible and avoids presenting an untested PyInstaller bundle as a
stable application.

## Artifact contents

The build copies all top-level Python utilities, `requirements.txt`, `config.json`,
and the user-facing Markdown documentation. It also generates:

- `Install-Dependencies.ps1` and `.cmd` to create a local `.venv` and install the
  repository dependency set.
- `Run-AgentKVM2USB.ps1` and `.cmd` to launch `kvmapp_gui.py` from that environment.
- `PORTABLE-README.md` with end-user installation, hardware, integrity, and
  uninstall guidance.

The archive does not install vendor drivers, write firmware, or register a system
service. Removing the extracted directory removes the application and its virtual
environment.

## Local build

Prerequisite: Python 3. The build itself uses only the Python standard library.
From the repository root:

```powershell
py -3 scripts\build_portable.py
```

To override the version embedded in the filename:

```powershell
py -3 scripts\build_portable.py --version 0.2.1
```

The script deletes and recreates `dist/`, stages a clean payload, and produces:

```text
dist/AgentKVM2USB-v<version>-windows-portable.zip
dist/AgentKVM2USB-v<version>-windows-portable.zip.sha256
```

The ZIP is written in sorted order with fixed member timestamps so identical input
files produce identical archive bytes.

## Checksum verification

The `.sha256` file uses the common `<hash>  <filename>` format. Verify a downloaded
artifact before extracting it:

```powershell
$Zip = ".\AgentKVM2USB-v0.2.0-windows-portable.zip"
$Expected = (Get-Content "$Zip.sha256").Split()[0]
$Actual = (Get-FileHash $Zip -Algorithm SHA256).Hash.ToLowerInvariant()
if ($Expected -ne $Actual) { throw "Checksum mismatch" }
```

## Offline candidate preparation

Use a reviewed public commit with all Git objects available locally, Git and
Python 3. No GitHub CLI, account, network or device is needed. The helper
checks that the specified commit is the full current HEAD and reads only
declared package inputs from that commit. Both packaging scripts must match
the commit. Local edits to payload files and untracked files are ignored.

```powershell
$Commit = git rev-parse --verify HEAD
if ($LASTEXITCODE -ne 0) { throw "Cannot identify the source commit" }
py -3 scripts\release.py --target $Commit --dry-run
```

The dry run verifies a temporary ZIP, prints the candidate receipt, and
discards its output. To keep the candidate, choose a new local directory.

```powershell
py -3 scripts\release.py --target $Commit --stage-dir ".\candidate-$Commit"
```

The command creates a new directory containing the ZIP, a SHA-256 checksum
and `candidate.json`. It refuses existing destinations. The default tag comes
from the committed SDK version. An explicit `--tag` must match that version.
Check the exit code and the receipt before using a candidate. Discard any
partial output from a failed run.

This helper cannot create releases, replace assets or authorize publication.
Submit the exact source and digest to the separate review process for the
intended channel. A local candidate still requires independent verification
and approval. New published bytes require a new version.

## Windows installation and hardware caveats

1. Install a current 64-bit Python 3 distribution.
2. Extract the ZIP to a user-writable directory.
3. Connect the Epiphan KVM2USB 3.0.
4. Run `Install-Dependencies.cmd` while internet access is available.
5. Run `Run-AgentKVM2USB.cmd`.

Full behavior cannot be validated without the physical device. Windows camera
capture depends on DirectShow/UVC, HID injection depends on `hidapi`, and friendly
camera enumeration depends on `pygrabber`. Endpoint security policy, USB device
control, camera privacy settings, or another process holding the capture device can
prevent discovery. Hardware-writing and firmware-flashing behavior is not added to
the package.

## Package Foundry integration

The latest GitHub Release is a discovery hint. The patterns in
`.package-foundry/package.json` identify candidate files.

```text
AgentKVM2USB-v*-windows-portable.zip
AgentKVM2USB-v*-windows-portable.zip.sha256
```

| Route | Current handling |
| --- | --- |
| Latest release | Discovery only |
| Scoop | Candidate with dependency bootstrap |
| Chocolatey | Candidate with dependency bootstrap |
| Local WinGet | Disabled |
| Official WinGet | Disabled |

Both candidate clients require the separate dependency installation step.
The current ZIP launches through `Run-AgentKVM2USB.cmd`. WinGet validation
rejected that nested file type. Reconsider local WinGet only after a supported
launcher passes native validation. Community publication remains disabled.

Before generating distribution metadata, verify the approved public source
commit, release tag, exact asset name and SHA-256 against the reviewed decision
for that channel and client. A sibling checksum alone cannot authorize delivery.
Stop if any evidence is missing or differs.
