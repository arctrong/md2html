from pathlib import Path

from build_cache import BuildCacheManager
from build_context import BuildContext
from cache_file_utils import CacheFileProcessingError
from cli_arguments_utils import CliArgDataObject
from md2html import parse_argument_file
from models.arguments import Arguments
from models.document import Document
from plugins_utils import feed_plugins_with_app_data

ANY_DOCUMENT = Document(output_file='whatever.html')


def find_single_instance_of_type(instances: list, instance_type: type):
    result = None
    for instance in instances:
        if isinstance(instance, instance_type):
            if result is None:
                result = instance
            else:
                raise Exception(f"More than one instances of "
                                f"type '{type(instance).__name__}' found.")
    return result


def relative_to_current_dir(path: Path):
    from_curr_dir = str(path.resolve().relative_to(Path("").absolute())).replace("\\", "/")
    if not from_curr_dir or from_curr_dir in ['./', '.']:
        return ''
    else:
        return from_curr_dir if from_curr_dir.endswith('/') else from_curr_dir + '/'


def build_context_for_test(full_rebuild: bool = False) -> BuildContext:
    return BuildContext(BuildCacheManager(), full_rebuild)


def parse_argument_file_for_test(argument_file_dict: dict, cli_args: CliArgDataObject,
                                 build_context: BuildContext = None) -> Arguments:
    arguments = parse_argument_file(argument_file_dict, cli_args)
    feed_plugins_with_app_data(arguments, build_context or build_context_for_test())
    return arguments


DAMAGED_JSON_TEXTS = [
    ('truncated', '{"foo": [{"input_file": "ref.txt", "outp'),
    ('empty', ''),
    ('merge conflict', '<<<<<<< HEAD\n{}\n=======\n{}\n>>>>>>> other\n'),
]


def write_text_file(path: Path, text: str) -> str:
    path.write_text(text, encoding='utf-8')
    return str(path).replace('\\', '/')


def write_damaged_cache(path: Path):
    write_text_file(path, 'incorrect JSON content')


def assert_cache_file_processing_error(test_case, raised_error, cache_file: str,
                                       cause_part: str):
    test_case.assertIsInstance(raised_error, CacheFileProcessingError)
    test_case.assertIsNotNone(raised_error.__cause__)
    message = str(raised_error)
    test_case.assertTrue(message.startswith(f"Error processing cache file '{cache_file}': "),
                         message)
    test_case.assertIn(cause_part, message)
    test_case.assertTrue(message.endswith(
        ". You can safely delete the file, or run with -f; either way all pages are rebuilt."),
        message)
