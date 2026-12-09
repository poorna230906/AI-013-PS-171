"""Validated command CSV ingestion with chronological ordering."""
import csv
from src.models.command_line import CommandLine
from src.models.command_type import CommandType


class CommandProcessor:
    def load(self, filepath):
        commands = []
        with open(filepath, newline="", encoding="utf-8-sig") as stream:
            for line, row in enumerate(csv.DictReader(stream), start=2):
                kind = (row.get("command") or "").strip().upper()
                if kind not in CommandType.__members__:
                    raise ValueError(f"unknown command {kind!r} on CSV line {line}")
                try:
                    command = CommandLine.from_csv_row({**row, "command": kind})
                except (KeyError, ValueError) as exc:
                    raise ValueError(f"invalid command on CSV line {line}: {exc}") from exc
                commands.append(command)
        return sorted(commands, key=lambda command: command.timestamp)
