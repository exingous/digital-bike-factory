"""The file of a training. It is written after each generation, so the training can be stopped at
any moment, also with the power button, and go on later as if it had never been stopped."""

import fcntl
import os
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, suppress
from pathlib import Path

from pydantic import BaseModel

from bikefactory.factory import DataError


def save_training(training: BaseModel, path: Path) -> None:
    """The old file stays until the new one is complete. So it can always be read, also when the
    computer stops right now."""
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.with_name(path.name + ".new")
    with unfinished.open("w", encoding="utf-8") as file:
        file.write(training.model_dump_json() + "\n")
        file.flush()
        os.fsync(file.fileno())  # really on the disk, not only on its way there
    unfinished.replace(path)


@contextmanager
def alone(file: Path) -> Iterator[None]:
    """Only one program at a time writes this training; the next one gets an error. An empty hidden
    file beside it is the lock. The system opens it when the program ends, however it ends."""
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.with_name(f".{file.name}.lock").open("w") as lock:
        for tries_left in reversed(range(5)):
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if not tries_left:
                    raise DataError(
                        f"{file} is being trained by another program: the training room, or a "
                        "command in another terminal. Stop that one first"
                    ) from None
                time.sleep(0.1)  # maybe `in_training` was only looking
        yield


def in_training(folder: Path) -> set[Path]:
    """The files in this folder, and in those inside it, that a program is training right now."""
    busy = set()
    for lock_file in folder.rglob(".*.json.lock"):
        with lock_file.open() as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                busy.add(lock_file.with_name(lock_file.name[1 : -len(".lock")]))
    return busy


def let_others_go_first() -> None:
    """Low priority: this program only gets the time that other programs leave."""
    with suppress(PermissionError):  # it is already as patient as possible
        os.nice(10)


def refuse_another(
    path: Path,
    was: Mapping[str, object],
    wanted: Mapping[str, object],
    option: str = "a file of its own: --training FILE",
) -> None:
    """An error if the file holds another training than the wanted one: they would get mixed up."""
    odd = [
        "it played weeks that were made up in another way than today's"
        if name == "runs_fingerprint"
        else "it drew its random numbers in an earlier version of the program, so it can't go on"
        if name == "luck"
        else f"{name.replace('_', ' ')} is {was.get(name)}, not {wanted.get(name)}"
        for name in {**was, **wanted}
        if was.get(name) != wanted.get(name)
    ]
    if odd:
        raise DataError(
            f"{path} holds another training:\n  {'\n  '.join(odd)}\nGive the new one {option}"
        )
