import json
import tempfile
import unittest
from pathlib import Path

from cli_arguments_utils import CliArgDataObject
from md2html import load_json_argument_file, parse_argument_file, create_build_context
from plugins_utils import feed_plugins_with_app_data
from .utils_for_tests import build_context_for_test, write_text_file, write_damaged_cache


class BuildContextStartUpTest(unittest.TestCase):
    def setUp(self):
        self._temp_dir = tempfile.TemporaryDirectory()
        temp_dir = Path(self._temp_dir.name)
        self.arg_file = write_text_file(temp_dir.joinpath('args.json'), '{}')
        self.backrefs_cache_path = temp_dir.joinpath('backrefs_cache.json')
        self.build_cache_path = temp_dir.joinpath('build_cache.json')

    def tearDown(self):
        self._temp_dir.cleanup()

    def _parse_arguments(self, documents_json: str, force: bool = False,
                         build_cache: bool = False, plugins_json: str = '{}'):
        build_cache_file = str(self.build_cache_path).replace('\\', '/')
        options = '"options": {"cache-file": "' + build_cache_file + '"}, ' if build_cache else ''
        cli_args = CliArgDataObject()
        if force:
            cli_args.force = True
        return parse_argument_file(load_json_argument_file(
            '{' + options + '"documents": ' + documents_json + ', "plugins": ' + plugins_json +
            '}'), cli_args)

    def _create_build_context(self, documents_json: str, force: bool = False,
                              build_cache: bool = False):
        arguments = self._parse_arguments(documents_json, force, build_cache)
        return create_build_context(arguments, self.arg_file)

    def _start_up(self, documents_json: str, build_cache: bool = False):
        # Simulates the orchestrator: repeats the start-up sequence of `main()` (parse the
        # arguments, create the build context, feed the plugins).
        # TODO Extract the orchestrator from `main()` (phase O of the fine-grained invalidation
        #  plan) and use the real one here.
        backrefs_cache_file = str(self.backrefs_cache_path).replace('\\', '/')
        arguments = self._parse_arguments(
            documents_json, build_cache=build_cache,
            plugins_json='{"back-references": {"cache": "' + backrefs_cache_file + '"}}')
        build_context = create_build_context(arguments, self.arg_file)
        feed_plugins_with_app_data(arguments, build_context)
        return build_context

    def _write_valid_newer_build_cache(self, documents):
        write_text_file(self.build_cache_path, json.dumps({
            'arg_file_mtime': Path(self.arg_file).stat().st_mtime + 1000,
            'primary_documents': {doc: {'output_file': doc.replace('.txt', '.html')}
                                  for doc in documents},
        }))

    def test_f_is_a_full_rebuild(self):
        build_context = self._create_build_context('[{"input": "a.txt"}, {"input": "b.txt"}]',
                                                   force=True)
        self.assertTrue(build_context.full_rebuild)

    def test_some_documents_forced_is_not_a_full_rebuild(self):
        build_context = self._create_build_context(
            '[{"input": "a.txt", "force": true}, {"input": "b.txt"}]')
        self.assertFalse(build_context.full_rebuild)

    def test_f_with_damaged_build_cache_succeeds(self):
        write_damaged_cache(self.build_cache_path)
        build_context = self._create_build_context('[{"input": "a.txt"}]', force=True,
                                                   build_cache=True)
        self.assertTrue(build_context.full_rebuild)

    def test_missing_build_cache_is_a_full_rebuild(self):
        build_context = self._create_build_context('[{"input": "a.txt"}]', build_cache=True)
        self.assertTrue(build_context.full_rebuild)

    def test_existing_build_cache_and_nothing_changed_is_incremental(self):
        self._write_valid_newer_build_cache(['a.txt'])
        build_context = self._create_build_context('[{"input": "a.txt"}]', build_cache=True)
        self.assertFalse(build_context.full_rebuild)

    def test_plugin_skips_damaged_cache_when_build_cache_is_missing(self):
        write_damaged_cache(self.backrefs_cache_path)
        build_context = self._start_up('[{"input": "a.txt"}]', build_cache=True)
        self.assertTrue(build_context.full_rebuild)


class BuildContextTest(unittest.TestCase):

    def test_request_full_rebuild_sets_the_flag_and_logs_every_reason(self):
        build_context = build_context_for_test()
        with self.assertLogs('build_context', level='INFO') as logs:
            build_context.request_full_rebuild('First reason')
            build_context.request_full_rebuild('Second reason')
        self.assertTrue(build_context.full_rebuild)
        self.assertEqual(len(logs.output), 2)
        self.assertIn('First reason - all documents will be regenerated', logs.output[0])
        self.assertIn('Second reason - all documents will be regenerated', logs.output[1])


if __name__ == '__main__':
    unittest.main()
