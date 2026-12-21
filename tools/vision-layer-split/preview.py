"""Optional board rendering via a dedicated local OP Studio instance."""

import json
import os
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

from PIL import Image


def resolve(name, explicit, variable, sibling=None):
    override = explicit or os.getenv(variable)
    if override:
        found = shutil.which(str(Path(override).expanduser()))
        if not found:
            raise ValueError(
                f"Cannot execute {name}. Check {variable} or the command line."
            )
        return Path(found).resolve()

    root = Path(__file__).resolve().parents[2]
    directories = [
        sibling,
        os.getenv("OP_BIN_DIR"),
        root / "target/release",
        root / "target/debug",
    ]
    for directory in directories:
        if directory and (found := shutil.which(str(Path(directory) / name))):
            return Path(found).resolve()
    found = shutil.which(name)
    return Path(found).resolve() if found else None


def tools(mode, op=None, host=None):
    if mode == "pillow":
        return None
    binary = resolve("op", op, "OP_BIN")
    server = resolve(
        "op-host-web-server",
        host,
        "OP_HOST_WEB_SERVER",
        binary.parent if binary else None,
    )
    if binary and server:
        return binary, server
    if mode == "op" or op or host:
        raise ValueError(
            "OP preview requires both op and op-host-web-server. Set OP_BIN_DIR or use --renderer pillow."
        )
    return None


def native_preview(source, target, binaries, expected_size):
    # The CLI discovers headless instances in TMPDIR and live editors in HOME.
    # Keep both directories isolated so the only managed instance is ours.
    op, host = binaries
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        scratch = work / "sample.op"
        shutil.copyfile(source, scratch)
        env = {
            "HOME": str(work),
            "TMPDIR": str(work),
            "PATH": os.defpath,
            "OPENPENCIL_DESKTOP_BIN": str(host),
        }
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = str(probe.getsockname()[1])

        def command(*args):
            return subprocess.run(
                [op, *args],
                cwd=work,
                env=env,
                check=True,
                stdout=subprocess.PIPE,
                timeout=90,
            ).stdout

        status = json.loads(
            command("start", "--headless", "--file", scratch, "--port", port)
        )
        if status.get("documentPath") != str(scratch) or status.get("port") != int(
            port
        ):
            raise RuntimeError("The CLI did not start a dedicated document instance")
        try:
            command(
                "--port",
                port,
                "export",
                "--item",
                "hero",
                "--output",
                target.resolve(),
                "--format",
                "png",
                "--scale",
                "1",
            )
        finally:
            command("stop")
        with Image.open(target) as image:
            if image.size != expected_size or image.format != "PNG":
                raise ValueError("Unexpected op export size or format")
            image.verify()
