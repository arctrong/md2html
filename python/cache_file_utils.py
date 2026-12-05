import json

from utils import AppError


class CacheFileProcessingError(AppError):
    """
    A cache file could not be read or processed. The file may be damaged, or it may be a bug,
    so the stack trace is shown.
    """

    def __init__(self, cache_file, cause: Exception):
        super().__init__(f"Error processing cache file '{cache_file}': "
                         f"{type(cause).__name__}: {cause}. You can safely delete the file, or "
                         f"run with -f; either way all pages are rebuilt.")


def read_cache_file(cache_file) -> dict:
    """
    Reads a JSON cache file. Such files are written by the program, so no content validation
    is reasonable here. Just the simplest possible checks are done.
    """
    try:
        with open(cache_file, 'r', encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            raise ValueError("not a JSON object at the top level")
        return data
    except Exception as e:
        raise CacheFileProcessingError(cache_file, e) from e
