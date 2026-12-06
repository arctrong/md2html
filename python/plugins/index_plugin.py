import json
import logging
from html import escape
from io import StringIO
from pathlib import Path
from typing import Any, Dict, Union, Optional

from argument_file_utils import complete_arguments_processing, merge_and_canonize_argument_file
from build_context import BuildContext
from cache_file_utils import read_cache_file
from cli_arguments_utils import CliArgDataObject
from models.document import Document
from models.options import Options
from models.page_metadata_handlers import PageMetadataHandlers
from output_utils import output_page
from plugins.md2html_plugin import Md2HtmlPlugin, MetadataProcessingResult
from plugins.plugin_utils import list_from_string_or_array
from utils import UserError, relativize_relative_resource, UniqueIndexer, slugify

logger = logging.getLogger(__name__)

MODULE_DIR = Path(__file__).resolve().parent

INDEX_ENTRY_ANCHOR_PREFIX = 'index_entry_'
INDEX_CONTENT_BLOCK_CLASS = "index-content"
INDEX_ENTRY_CLASS = "index-entry"
INDEX_LETTER_ID_PREFIX = "index_letter_"
INDEX_LETTER_CLASS = "index-letter"
INDEX_LETTERS_BLOCK_CLASS = "index_letters"
ANCHOR_NAME_LENGTH_LIMIT = 50


def _create_title_attr(title):
    return f' title="{escape(title)}"' if title else ''


def _generate_content(index_cache, add_letters, add_letters_block) -> str:
    index_entries = {}
    for entries in index_cache.values():
        for entry in entries:
            anchor_list = index_entries.setdefault(entry["entry"], [])
            anchor_list.append((entry["link"], entry["title"]))

    content = StringIO()
    letter_links = StringIO()
    current_letter = ""
    for term, links in sorted(index_entries.items(), key=lambda v: v[0].lower()):

        if add_letters or add_letters_block:
            letter = term[0:1].upper() if term else ""
            if letter != current_letter:
                current_letter = letter
                index_letter_id = INDEX_LETTER_ID_PREFIX + current_letter
                if add_letters:
                    content.write(f'<p class="{INDEX_LETTER_CLASS}">'
                                  f'<a id="{index_letter_id}"></a>{current_letter}</p>\n')
                else:
                    content.write(f'<a name="{index_letter_id}"></a>\n')
                if add_letters_block:
                    letter_links.write(f'<a href="#{index_letter_id}">{current_letter}</a> ')

        if len(links) > 1:
            links_string = StringIO()
            count = 0
            for link, title in links:
                count += 1
                links_string.write(f'{", " if count > 1 else ""}<a href="{link}"'
                                   f'{_create_title_attr(title)}>{count}</a>')
            content.write(f'<p class="{INDEX_ENTRY_CLASS}">{term}: '
                          f'{links_string.getvalue()}</p>\n')
        else:
            link, title = links[0]
            content.write(f'<p class="{INDEX_ENTRY_CLASS}">'
                          f'<a href="{link}"{_create_title_attr(title)}>{term}</a></p>\n')

    letter_links = letter_links.getvalue()
    return (f'<p class="{INDEX_LETTERS_BLOCK_CLASS}">{letter_links}</p>\n'
            if letter_links else '') + (f'<div class="{INDEX_CONTENT_BLOCK_CLASS}">\n'
                                        f'{content.getvalue()}\n</div>')


class IndexData:
    def __init__(self):
        self.index_cache_file = None
        self.index_cache_relative = False
        self.add_letters = False
        self.add_letters_block = False

        self.document_dict = None
        self.document = None

        self.current_link_page = ''
        self.unique_indexer: Any[UniqueIndexer, None] = None
        self.index_cache = {}
        self.cached_page_resets = set()


class IndexPlugin(Md2HtmlPlugin):

    def __init__(self):
        super().__init__()
        self.build_context: Optional[BuildContext] = None
        self.index_data = {}
        self.finalization_started = False
        self.all_plugins = []
        self.app_options = None

    def accept_data(self, data):
        self.assure_accept_data_once()
        self.validate_data_with_file(data, MODULE_DIR.joinpath('index_schema.json'))
        for marker, data_dict in data.items():
            index_data = IndexData()
            index_data.document_dict = {k: v for k, v in data_dict.items()}
            index_data.document_dict.pop('index-cache', None)
            index_data.document_dict.pop('index-cache-relative', None)
            index_data.document_dict.pop('letters', None)
            index_data.document_dict.pop('letters-block', None)
            index_data.index_cache_file = data_dict["index-cache"]
            index_data.index_cache_relative = data_dict.get("index-cache-relative",
                                                            index_data.index_cache_relative)
            index_data.add_letters = data_dict.get("letters", index_data.add_letters)
            index_data.add_letters_block = data_dict.get("letters-block",
                                                         index_data.add_letters_block)
            self.index_data[marker.upper()] = index_data

    def is_blank(self) -> bool:
        return not bool(self.index_data)

    def pre_initialize(self, argument_file: dict, cli_args: CliArgDataObject,
                       plugins: list) -> Dict[str, Any]:
        argument_file = argument_file.copy()
        document_dicts = []
        for index_data in self.index_data.values():
            index_data.document_dict["input"] = "fictional.txt"
            document_dicts.append(index_data.document_dict)

        argument_file['documents'] = document_dicts
        canonized_argument_file = merge_and_canonize_argument_file(argument_file, cli_args)
        arguments, extra_plugin_data = complete_arguments_processing(canonized_argument_file,
                                                                     plugins)
        i = 0
        for index_data in self.index_data.values():
            index_data.document = arguments.documents[i]
            i += 1
            index_data.document.input_file = None

            if index_data.index_cache_relative:
                index_data.index_cache_file = str(Path(index_data.document.output_file).parent
                                                  .joinpath(index_data.index_cache_file)
                                                  ).replace('\\', '/')

        return extra_plugin_data

    def accept_app_data(self, plugins: list, options: Options,
                        metadata_handlers: PageMetadataHandlers, build_context: BuildContext):
        self.build_context = build_context
        self.all_plugins = plugins
        self.app_options = options
        for index_data in self.index_data.values():
            index_data.index_cache = self._load_index_cache(index_data.index_cache_file)

    def _load_index_cache(self, index_cache_file: str) -> dict:
        if self.build_context.full_rebuild:
            return {}
        if not Path(index_cache_file).exists():
            self.build_context.request_full_rebuild(
                f"Index plugin cache file '{index_cache_file}' does not exist")
            return {}
        return read_cache_file(index_cache_file)

    def page_metadata_handlers(self):
        return [(self, marker, False) for marker in self.index_data.keys()]

    def accept_page_metadata(self, doc: Document, marker: str, metadata_str: str,
                             metadata_section: str,
                             visited_markers: Union[Dict[str, None], None] = None,
                             phase: int = 1, data_from_prev_phase=None
                             ) -> MetadataProcessingResult:
        try:
            terms = list_from_string_or_array(metadata_str.strip())
        except UserError as e:
            raise UserError(f"Error in index entry: {str(e)}")

        index_data = self.index_data[marker.upper()]

        anchor_name = "_".join(terms)
        anchor_name = slugify(anchor_name)[:ANCHOR_NAME_LENGTH_LIMIT]
        anchor_name = index_data.unique_indexer.get_unique(anchor_name)
        anchor_name = f'{INDEX_ENTRY_ANCHOR_PREFIX}{marker.lower()}_{anchor_name}'

        anchor_text = f'<a name="{anchor_name}"></a>'

        anchors = index_data.index_cache[doc.output_file]

        for term in terms:
            normalized_entry = term.strip()
            anchors.append({"entry": normalized_entry,
                            "link": f'{index_data.current_link_page}#{anchor_name}',
                            "title": doc.title})

        return MetadataProcessingResult(anchor_text)

    def new_page(self, doc: Document):
        if self.finalization_started:
            return
        for index_data in self.index_data.values():
            index_data.index_cache[doc.output_file] = []
            index_data.cached_page_resets.add(doc.output_file)
            index_data.current_link_page = relativize_relative_resource(
                doc.output_file, index_data.document.output_file)
            index_data.unique_indexer = UniqueIndexer()

    def finalize(self):
        self.finalization_started = True
        build_cache = self.build_context.build_cache

        for index_data in self.index_data.values():
            if not index_data.cached_page_resets:
                logger.info('Index file is up-to-date. Skipping: %s',
                            index_data.document.output_file)
                # TODO Called two times, need to revise, and probably to centralize this logic
                build_cache.record_standalone_derived_document(
                    index_data.document.output_file)
                build_cache.record_standalone_derived_document(
                    index_data.index_cache_file)
                continue

            for plugin in self.all_plugins:
                plugin.new_page(index_data.document)

            substitutions = {'content': _generate_content(index_data.index_cache,
                                                          index_data.add_letters,
                                                          index_data.add_letters_block)}

            output_page(index_data.document, self.all_plugins, substitutions)

            with open(index_data.index_cache_file, 'w', encoding="utf-8") as cache_file:
                json.dump(index_data.index_cache, cache_file, indent=2)
            build_cache.record_standalone_derived_document(
                index_data.index_cache_file)

            # TODO Called two times, need to revise, and probably to centralize this logic
            build_cache.record_standalone_derived_document(
                index_data.document.output_file)

            logger.info('Index file generated: %s', index_data.document.output_file)
