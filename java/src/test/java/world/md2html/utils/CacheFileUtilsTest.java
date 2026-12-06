package world.md2html.utils;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Path;
import java.util.Collections;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static world.md2html.testutils.TestUtils.DAMAGED_JSON_TEXTS;
import static world.md2html.testutils.TestUtils.assertCacheFileProcessingError;
import static world.md2html.testutils.TestUtils.writeTextFile;
import static world.md2html.utils.CacheFileUtils.readCacheFile;

class CacheFileUtilsTest {

    private static final TypeReference<Map<String, List<Integer>>> TYPE =
            new TypeReference<Map<String, List<Integer>>>() {};

    @TempDir
    Path tempDir;

    @Test
    void validObject_isReturned() throws Exception {
        String cacheFile = writeTextFile(tempDir.resolve("cache.json"), "{\"a\": [1]}");
        assertEquals(Collections.singletonMap("a", Collections.singletonList(1)),
                readCacheFile(cacheFile, TYPE));
    }

    @Test
    void invalidJson_givesCacheFileProcessingError() throws Exception {
        for (Map.Entry<String, String> damaged : DAMAGED_JSON_TEXTS) {
            String cacheFile = writeTextFile(tempDir.resolve("cache.json"), damaged.getValue());
            CacheFileProcessingError error = assertThrows(CacheFileProcessingError.class,
                    () -> readCacheFile(cacheFile, TYPE), damaged.getKey());
            assertTrue(error.getCause() instanceof JsonProcessingException, damaged.getKey());
            assertCacheFileProcessingError(error, cacheFile, "Exception: ");
        }
    }

    @Test
    void notAnObject_givesCacheFileProcessingError() throws Exception {
        String cacheFile = writeTextFile(tempDir.resolve("cache.json"), "[1, 2]");
        CacheFileProcessingError error = assertThrows(CacheFileProcessingError.class,
                () -> readCacheFile(cacheFile, TYPE));
        assertCacheFileProcessingError(error, cacheFile,
                "IllegalArgumentException: not a JSON object at the top level");
    }

    @Test
    void wrongShape_givesCacheFileProcessingError() throws Exception {
        String cacheFile = writeTextFile(tempDir.resolve("cache.json"), "{\"a\": 5}");
        CacheFileProcessingError error = assertThrows(CacheFileProcessingError.class,
                () -> readCacheFile(cacheFile, TYPE));
        assertTrue(error.getCause() instanceof JsonProcessingException);
        assertCacheFileProcessingError(error, cacheFile, "MismatchedInputException: ");
    }
}
