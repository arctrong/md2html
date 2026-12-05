import tempfile
import unittest

from build_context import BuildContext
from cache_file_utils import CacheFileProcessingError
from md2html import *
from page_metadata_utils import apply_and_merge_metadata_handlers
from plugins.index_plugin import IndexPlugin
from .utils_for_tests import find_single_instance_of_type, parse_argument_file_for_test, \
    build_context_for_test, assert_cache_file_processing_error, write_text_file, \
    write_damaged_cache


def _find_single_plugin(plugins):
    return find_single_instance_of_type(plugins, IndexPlugin)


class IndexPluginTest(unittest.TestCase):

    def test_notActivated_no_plugin_def(self):
        argument_file_dict = load_json_argument_file(
            '{"documents": [{"input": "index.txt"}], "plugins": {}}')
        args = parse_argument_file_for_test(argument_file_dict, CliArgDataObject())
        self.assertIsNone(_find_single_plugin(args.plugins))

    def test_notActivated_with_empty_plugin_def(self):
        argument_file_dict = load_json_argument_file(
            '{"documents": [{"input": "index.txt"}], "plugins": {"index": {} }}')
        args = parse_argument_file_for_test(argument_file_dict, CliArgDataObject())
        self.assertIsNone(_find_single_plugin(args.plugins))

    def test_minimal(self):
        argument_file_dict = load_json_argument_file(
            '{"documents": [{"input": "whatever.txt"}], '
            '"plugins": {'
            '"index": {"index": {"output": "index_page.html", "index-cache": "index_cache.json"}}'
            '}}')
        args = parse_argument_file_for_test(argument_file_dict, CliArgDataObject())
        plugin = _find_single_plugin(args.plugins)

        doc = args.documents[0]
        metadata_handlers = register_page_metadata_handlers(args.plugins)

        page_text = "before <!--index entry 1--> after"
        plugin.new_page(doc)
        processed_page = apply_and_merge_metadata_handlers(page_text, metadata_handlers, doc)
        self.assertNotEqual(processed_page, page_text)

        page_text = "before <!--index1 entry 1--> after"
        plugin.new_page(doc)
        processed_page = apply_and_merge_metadata_handlers(page_text, metadata_handlers, doc)
        self.assertEqual(processed_page, page_text)

        page_text = 'before <!--index ["entry 1", "entry 2"] --> after'
        plugin.new_page(doc)
        processed_page = apply_and_merge_metadata_handlers(page_text, metadata_handlers, doc)
        self.assertNotEqual(processed_page, page_text)

    def test_several_indexes(self):
        argument_file_dict = load_json_argument_file(
            '{"documents": [{"input": "whatever.txt"}], '
            '"plugins": {'
            '"index": {"index1": {"output": "index_page1.html", "index-cache": "cache1.json"}, '
            '          "index2": {"output": "index_page2.html", "index-cache": "cache2.json"}'
            '         }'
            '}}')
        args = parse_argument_file_for_test(argument_file_dict, CliArgDataObject())
        plugin = _find_single_plugin(args.plugins)

        doc = args.documents[0]
        metadata_handlers = register_page_metadata_handlers(args.plugins)

        page_text = "before <!--index1 entry 1--> after"
        plugin.new_page(doc)
        processed_page = apply_and_merge_metadata_handlers(page_text, metadata_handlers, doc)
        self.assertNotEqual(processed_page, page_text)

        page_text = "before <!--index2 entry 1--> after"
        plugin.new_page(doc)
        processed_page = apply_and_merge_metadata_handlers(page_text, metadata_handlers, doc)
        self.assertNotEqual(processed_page, page_text)

        page_text = "before <!--index5 entry 1--> after"
        plugin.new_page(doc)
        processed_page = apply_and_merge_metadata_handlers(page_text, metadata_handlers, doc)
        self.assertEqual(processed_page, page_text)


class IndexPluginCacheFileTest(unittest.TestCase):

    def setUp(self):
        self._temp_dir = tempfile.TemporaryDirectory()
        self.cache_path = Path(self._temp_dir.name).joinpath('index_cache.json')
        self.cache_file = str(self.cache_path).replace('\\', '/')

    def tearDown(self):
        self._temp_dir.cleanup()

    def _parse(self, build_context: BuildContext) -> IndexPlugin:
        args = parse_argument_file_for_test(load_json_argument_file(
            '{"documents": [{"input": "page.txt"}], "plugins": {"index": {"index": '
            '{"output": "index_page.html", "index-cache": "' + self.cache_file + '"}}}}'),
            CliArgDataObject(), build_context)
        return _find_single_plugin(args.plugins)

    def test_valid_cache_is_read(self):
        write_text_file(self.cache_path,
                        '{"page.html": [{"entry": "e", "link": "l", "title": "t"}]}')
        build_context = build_context_for_test()
        plugin = self._parse(build_context)
        self.assertEqual(plugin.index_data['INDEX'].index_cache,
                         {'page.html': [{'entry': 'e', 'link': 'l', 'title': 't'}]})
        self.assertFalse(build_context.full_rebuild)

    def test_damaged_cache_gives_cache_file_processing_error(self):
        write_damaged_cache(self.cache_path)
        with self.assertRaises(CacheFileProcessingError) as context:
            self._parse(build_context_for_test())
        assert_cache_file_processing_error(self, context.exception, self.cache_file,
                                           'JSONDecodeError: ')

    def test_full_rebuild_does_not_read_the_cache(self):
        write_damaged_cache(self.cache_path)
        build_context = build_context_for_test(full_rebuild=True)
        plugin = self._parse(build_context)
        self.assertEqual(plugin.index_data['INDEX'].index_cache, {})

    def test_missing_cache_requests_full_rebuild(self):
        build_context = build_context_for_test()
        with self.assertLogs('build_context', level='INFO') as logs:
            self._parse(build_context)
        self.assertTrue(build_context.full_rebuild)
        self.assertIn(f"Index plugin cache file '{self.cache_file}' does not exist",
                      logs.output[0])


# TODO Also test page flows with index.
