import os
import shutil
import time
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

import helpers as h

PAGES = ('page1', 'page2')
OUTPUT_PAGES = tuple(f'{page}.html' for page in PAGES) + ('index_page.html',)
ALL_INDEXED_PAGES = {'page1.html', 'page2.html'}


# TODO Remove the condition when the fix of the bug `bug_damaged_or_missing_cache_files` (design
#  notes) is ported to Java.
@unittest.skipUnless(os.getenv("IMPLEMENTATION") == "py",
                     "Skipping class because IMPLEMENTATION is not 'py'. "
                     "Java version is not implemented yet.")
class IndexPluginIncrementalPluginCacheE2eTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.INPUT_DIR = Path(h.INPUT_DIR).joinpath('IndexIncrementalPluginCacheTest')
        cls.SOURCE_DIR = Path(h.WORKING_DIR).joinpath(
            'test_output/common/IndexIncrementalPluginCacheE2eTest')
        h.recreate_directory(cls.SOURCE_DIR)
        for page in PAGES:
            shutil.copy(cls.INPUT_DIR.joinpath(f'{page}.txt'), cls.SOURCE_DIR)
        cls.OUTPUT_DIR = h.prepare_output_directory(cls.__name__)
        cls.BUILD_CACHE = str(Path(cls.OUTPUT_DIR).joinpath('build_cache.json'))
        cls.INDEX_CACHE = str(Path(cls.OUTPUT_DIR).joinpath('index_cache.json')
                              ).replace('\\', '/')

    def test(self):
        self.step_initial_cached_build()
        self.step_missing_plugin_cache_keeps_index_entry_of_unchanged_page()

    def step_initial_cached_build(self):
        self.assert_build_succeeds()
        self.assertTrue(Path(self.INDEX_CACHE).is_file())
        self.assertEqual(self.indexed_pages(), ALL_INDEXED_PAGES)

    def step_missing_plugin_cache_keeps_index_entry_of_unchanged_page(self):
        Path(self.INDEX_CACHE).unlink()
        time.sleep(0.2)
        source = self.SOURCE_DIR.joinpath('page1.txt')
        source.write_text(source.read_text(encoding='utf-8') + '\nEdited.\n', encoding='utf-8')
        mtimes = self.output_mtimes()

        returncode, stdout, _ = self.run_build('--verbose')
        self.assertEqual(returncode, 0)
        self.assertIn(f"Index plugin cache file '{self.INDEX_CACHE}' does not exist - "
                      f"all documents will be regenerated", stdout)
        for name in OUTPUT_PAGES:
            self.assertNotEqual(self.output_mtimes()[name], mtimes[name],
                                f'{name} was not rebuilt')
        self.assertTrue(Path(self.INDEX_CACHE).is_file())
        self.assertEqual(self.indexed_pages(), ALL_INDEXED_PAGES)

    def assert_build_succeeds(self):
        returncode, stdout, _ = self.run_build()
        self.assertEqual((returncode, stdout.strip()), (0, ''))

    def run_build(self, *extra_args):
        return h.run_with_capture([
            '--input-root', str(self.SOURCE_DIR),
            '--output-root', self.OUTPUT_DIR,
            '--argument-file', str(self.INPUT_DIR.joinpath('md2html_args.json')),
            '--cache-file', self.BUILD_CACHE,
            *extra_args,
        ])

    def output_mtimes(self):
        return {name: Path(self.OUTPUT_DIR).joinpath(name).stat().st_mtime_ns
                for name in OUTPUT_PAGES}

    def indexed_pages(self):
        with open(Path(self.OUTPUT_DIR).joinpath('index_page.html'), encoding='utf-8') as file:
            page = BeautifulSoup(file, 'html.parser')
        return {a['href'].split('#')[0] for a in page.find_all('a', href=True)
                if '#index_entry_' in a['href']}


if __name__ == '__main__':
    unittest.main()
