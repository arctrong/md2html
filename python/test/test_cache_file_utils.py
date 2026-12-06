import tempfile
import unittest
from pathlib import Path

from cache_file_utils import CacheFileProcessingError, read_cache_file
from .utils_for_tests import DAMAGED_JSON_TEXTS, assert_cache_file_processing_error, \
    write_text_file


class ReadCacheFileTest(unittest.TestCase):

    def setUp(self):
        self._temp_dir = tempfile.TemporaryDirectory()
        self.cache_path = Path(self._temp_dir.name).joinpath('cache.json')

    def tearDown(self):
        self._temp_dir.cleanup()

    def test_valid_object_is_returned(self):
        cache_file = write_text_file(self.cache_path, '{"a": [1]}')
        self.assertEqual(read_cache_file(cache_file), {'a': [1]})

    def test_invalid_json_gives_cache_file_processing_error(self):
        for name, text in DAMAGED_JSON_TEXTS:
            with self.subTest(name):
                cache_file = write_text_file(self.cache_path, text)
                with self.assertRaises(CacheFileProcessingError) as context:
                    read_cache_file(cache_file)
                assert_cache_file_processing_error(self, context.exception, cache_file,
                                                   'JSONDecodeError: ')

    def test_not_an_object_gives_cache_file_processing_error(self):
        cache_file = write_text_file(self.cache_path, '[1, 2]')
        with self.assertRaises(CacheFileProcessingError) as context:
            read_cache_file(cache_file)
        assert_cache_file_processing_error(self, context.exception, cache_file,
                                           'ValueError: not a JSON object at the top level')


if __name__ == '__main__':
    unittest.main()
