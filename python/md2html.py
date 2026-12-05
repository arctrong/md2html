import logging
import os
import sys
import time
import traceback
from datetime import timedelta
from pathlib import Path
from typing import Optional

from argument_file_utils import load_json_argument_file, complete_arguments_processing, \
    merge_and_canonize_argument_file
from build_cache import BuildCacheManager
from build_context import BuildContext
from cli_arguments_utils import parse_cli_arguments, CliError, CliArgDataObject
from models.arguments import Arguments
from output_utils import output_page, MARKDOWN
from page_metadata_utils import register_page_metadata_handlers, apply_metadata_handlers, \
    join_parsing_results
from plugins_utils import instantiate_plugins, filter_non_blank_plugins, add_extra_plugin_data, \
    complete_plugins_initialization, feed_plugins_with_documents, feed_plugins_with_app_data
from utils import UserError, AppError, read_lines_from_commented_json_file, \
    read_lines_from_cached_file, relativize_relative_resource

logger = logging.getLogger(__name__)

WORKING_DIR = Path(__file__).resolve().parent

def configure_logging(verbose: bool):
    if verbose:
        logging.basicConfig(level=logging.DEBUG, format="%(message)s", stream=sys.stdout)
    else:
        logging.disable(logging.CRITICAL)


def _is_output_up_to_date(document, build_cache: BuildCacheManager) -> bool:
    input_path = Path(document.input_file)
    output_path = Path(document.output_file)
    if document.force or not output_path.exists():
        return False
    output_file_mtime = os.path.getmtime(output_path)
    input_file_mtime = os.path.getmtime(input_path)
    if output_file_mtime <= input_file_mtime:
        return False
    if build_cache.has_stale_dependencies(document.input_file, output_file_mtime):
        return False
    return True


def md2html(document, plugins, metadata_handlers, deferred_pages,
            build_cache: BuildCacheManager):

    skipped = _is_output_up_to_date(document, build_cache)
    build_cache.record_primary_document(document.input_file, document.output_file, skipped)
    if skipped:
        logger.info(f'The output file is up-to-date. Skipping: {document.output_file}')
        return

    for plugin in plugins:
        plugin.new_page(document)

    try:
        md_lines = read_lines_from_cached_file(document.input_file)
    except FileNotFoundError as e:
        raise UserError(f"Error processing page: {type(e).__name__}: {e}")

    apply_metadata_result = apply_metadata_handlers(md_lines, metadata_handlers, document)

    if apply_metadata_result.deferPage:
        deferred_pages[document.output_file] = (document, apply_metadata_result)
        return

    md_lines = join_parsing_results(apply_metadata_result.parsingResults, metadata_handlers,
                                    document)
    MARKDOWN.reset()
    substitutions = {'content': MARKDOWN.convert(source=md_lines),
                     'source_file': relativize_relative_resource(document.input_file,
                                                                 document.output_file)}

    output_page(document, plugins, substitutions)

    logger.info('Output file generated: %s', document.output_file)


def md2html_phase2(arguments, deferred_pages):
    for output_file, (document, apply_metadata_result) in deferred_pages.items():
        try:
            md_lines = join_parsing_results(apply_metadata_result.parsingResults,
                                            arguments.metadata_handlers, document)
            MARKDOWN.reset()
            substitutions = {
                'content': MARKDOWN.convert(source=md_lines),
                'source_file': relativize_relative_resource(document.input_file,
                                                            document.output_file)
            }

            output_page(document, arguments.plugins, substitutions)

            logger.info('Output file generated: %s', document.output_file)

        except UserError as e:
            raise UserError(f"Error processing input file '{document.input_file}': "
                            f"{type(e).__name__}: {e}")


def parse_argument_file(argument_file_dict: dict, cli_args: CliArgDataObject) -> Arguments:
    canonized_arguments_dict = merge_and_canonize_argument_file(argument_file_dict, cli_args)
    plugins = instantiate_plugins(canonized_arguments_dict['plugins'])
    # Plugins are not initialized yet, but 'page-variables' plugin will be used in the
    # following call. Still particularly this plugin is already fully functional.
    arguments, extra_plugin_data = complete_arguments_processing(
        canonized_arguments_dict, plugins)
    add_extra_plugin_data(extra_plugin_data, plugins)
    complete_plugins_initialization(argument_file_dict, cli_args, plugins)
    feed_plugins_with_documents(plugins, arguments.documents)
    plugins = filter_non_blank_plugins(plugins)
    arguments.plugins = [plugin for plugin in plugins.values()]
    arguments.metadata_handlers = register_page_metadata_handlers(arguments.plugins)
    return arguments


def create_build_context(arguments: Arguments, argument_file: Optional[str]) -> BuildContext:
    full_rebuild = all(document.force for document in arguments.documents)
    build_cache = BuildCacheManager()
    if arguments.options.cache_file:
        if not argument_file:
            raise UserError('A build cache requires an argument file: '
                            'the cache tracks its changes.')
        build_cache.load_build_cache(arguments.options.cache_file, argument_file,
                                     ignore_damaged=full_rebuild)
        if build_cache.get_force_all(arguments.documents):
            full_rebuild = True
    return BuildContext(build_cache, full_rebuild)


def main():
    try:
        start_moment = time.monotonic()

        try:
            cli_args = parse_cli_arguments(sys.argv[1:])
        except CliError:
            # This exception is also raised when the user asks for the help info that may look
            # illogical. But when this program is run from inside a script, this situation must
            # be considered as an error so an error code > 0 is always returned.
            sys.exit(1)

        if cli_args.argument_file:
            argument_file_string = read_lines_from_commented_json_file(cli_args.argument_file)
            try:
                argument_file_dict = load_json_argument_file(argument_file_string)
            except UserError as e:
                raise UserError(f"Error reading argument file '{cli_args.argument_file}': "
                                f"{type(e).__name__}: {e}")
        else:
            argument_file_dict = {"documents": [{}],
                                  # When run without argument file, need to implicitly add
                                  # plugin for page title extraction from the source text.
                                  "plugins": {"page-variables": {
                                          "VARIABLES": {"only-at-page-start": True}}}
                                  }

        try:
            arguments = parse_argument_file(argument_file_dict, cli_args)
        except UserError as e:
            raise UserError(f"Error parsing argument file '{cli_args.argument_file}': "
                            f"{type(e).__name__}: {e}")

        configure_logging(arguments.options.verbose)

        build_context = create_build_context(arguments, cli_args.argument_file)
        feed_plugins_with_app_data(arguments, build_context)
        if build_context.full_rebuild:
            for document in arguments.documents:
                document.force = True

        deferred_pages = {}

        for document in arguments.documents:
            try:

                # TODO Consider removing `plugins` argument and using only `plugins.values()`.

                md2html(document, arguments.plugins, arguments.metadata_handlers,
                        deferred_pages, build_context.build_cache)
            except UserError as e:
                error_input_file = document.input_file
                raise UserError(f"Error processing input file '{error_input_file}': "
                                f"{type(e).__name__}: {e}")

        if deferred_pages:
            md2html_phase2(arguments, deferred_pages)

        for plugin in arguments.plugins:
            try:
                plugin.finalize()
            except UserError as e:
                raise UserError(f"Error executing finalization action in plugin " +
                                f"'{type(plugin).__name__}': {e}")

        if arguments.options.cache_file:
            build_context.build_cache.delete_obsolete_files()
            build_context.build_cache.save_build_cache()

        end_moment = time.monotonic()
        logger.info('Finished in: %s', str(timedelta(seconds=end_moment - start_moment)))
    except AppError as e:
        # Printed, not logged: logging is switched off when not verbose.
        if e.show_stack_trace:
            traceback.print_exception(type(e), e, e.__traceback__)
            sys.stderr.flush()
        print(str(e))
        sys.exit(1)


if __name__ == '__main__':
    main()
