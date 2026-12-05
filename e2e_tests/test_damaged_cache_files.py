import os
import shutil
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

import helpers as h

PAGES = ('def', 'ref1')
OUTPUT_PAGES = tuple(f'{page}.html' for page in PAGES) + ('index_page.html',)
ALL_BACK_LINKS = ['ref1.html#backref_ref_cache_def']
ALL_INDEXED_PAGES = {'def.html', 'ref1.html'}
MESSAGE_END = ". You can safely delete the file, or run with -f; either way all pages are rebuilt."
STACK_TRACE_MARKER = {'py': 'Traceback (most recent call last):', 'java': '\tat '}
# Fixed in the argument file, relative to the E2E working directory.
BACKREFS_CACHE = 'test_output/common/DamagedCacheFilesE2eTest/backrefs_cache.json'


@unittest.skipUnless(os.getenv("IMPLEMENTATION") == "py",
                     "Skipping class because IMPLEMENTATION is not 'py'. "
                     "Java version is not implemented yet.")
class DamagedCacheFilesE2eTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.INPUT_DIR = Path(h.INPUT_DIR).joinpath('DamagedCacheFilesTest')
        cls.SOURCE_DIR = Path(h.WORKING_DIR).joinpath('test_output/common/DamagedCacheFilesE2eTest')
        h.recreate_directory(cls.SOURCE_DIR)
        for page in PAGES:
            shutil.copy(cls.INPUT_DIR.joinpath(f'{page}.txt'), cls.SOURCE_DIR)
        cls.OUTPUT_DIR = h.prepare_output_directory(cls.__name__)
        cls.BUILD_CACHE = str(Path(cls.OUTPUT_DIR).joinpath('build_cache.json'))
        cls.INDEX_CACHE = str(Path(cls.OUTPUT_DIR).joinpath('index_cache.json')
                              ).replace('\\', '/')
        cls.ALL_CACHES = (cls.BUILD_CACHE, BACKREFS_CACHE, cls.INDEX_CACHE)

    def test(self):
        self.step_initial_cached_build()
        self.step_damaged_cache_gives_clear_error()
        self.step_f_recovers_from_damaged_caches()
        self.step_next_run_is_incremental_after_f()

    def step_initial_cached_build(self):
        self.assert_build_succeeds()
        for cache_file in self.ALL_CACHES:
            self.assertTrue(self.cache_path(cache_file).is_file(), cache_file)
        self.assert_complete_content()

    def step_damaged_cache_gives_clear_error(self):
        self.damage(BACKREFS_CACHE)
        returncode, stdout, stderr = self.run_build()
        self.assertEqual(returncode, 1)
        message = stdout.strip()
        self.assertTrue(message.startswith(f"Error processing cache file '{BACKREFS_CACHE}': "),
                        message)
        self.assertTrue(message.endswith(MESSAGE_END), message)
        self.assertNotIn('\n', message)
        self.assertIn(STACK_TRACE_MARKER[h.IMPLEMENTATION], stderr)

    def step_f_recovers_from_damaged_caches(self):
        for cache_file in self.ALL_CACHES:
            self.damage(cache_file)
        mtimes = self.output_mtimes()

        self.assert_build_succeeds('-f')
        self.assert_all_rebuilt(mtimes)
        self.assert_complete_content()

    def step_next_run_is_incremental_after_f(self):
        mtimes = self.output_mtimes()
        self.assert_build_succeeds()
        self.assertEqual(self.output_mtimes(), mtimes)

    def assert_build_succeeds(self, *extra_args):
        returncode, stdout, _ = self.run_build(*extra_args)
        self.assertEqual((returncode, stdout.strip()), (0, ''))

    def assert_all_rebuilt(self, mtimes_before):
        mtimes = self.output_mtimes()
        for name in OUTPUT_PAGES:
            self.assertNotEqual(mtimes[name], mtimes_before[name], f'{name} was not rebuilt')

    def assert_complete_content(self):
        self.assertEqual(self.def_back_link_hrefs(), ALL_BACK_LINKS)
        self.assertEqual(self.indexed_pages(), ALL_INDEXED_PAGES)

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

    def read_output(self, name) -> BeautifulSoup:
        with open(Path(self.OUTPUT_DIR).joinpath(name), encoding='utf-8') as file:
            return BeautifulSoup(file, 'html.parser')

    def def_back_link_hrefs(self):
        page = self.read_output('def.html')
        return [link['href'] for link in page.body.find('sup').find_all('a', class_='ref')]

    def indexed_pages(self):
        page = self.read_output('index_page.html')
        return {a['href'].split('#')[0] for a in page.find_all('a', href=True)
                if '#index_entry_' in a['href']}

    @staticmethod
    def cache_path(cache_file) -> Path:
        return Path(h.WORKING_DIR).joinpath(cache_file)

    def damage(self, cache_file):
        self.cache_path(cache_file).write_text('incorrect JSON content', encoding='utf-8')


if __name__ == '__main__':
    unittest.main()
