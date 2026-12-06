package world.md2html.buildcache;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import world.md2html.utils.CacheFileProcessingError;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Collections;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static world.md2html.testutils.TestUtils.assertCacheFileProcessingError;
import static world.md2html.testutils.TestUtils.writeDamagedCache;
import static world.md2html.testutils.TestUtils.writeTextFile;

class BuildCacheDamagedFileTest {

    @TempDir
    Path tempDir;

    private String argFile;
    private Path cachePath;
    private String cacheFile;

    @BeforeEach
    void setUp() throws IOException {
        argFile = writeTextFile(tempDir.resolve("args.json"), "{}");
        cachePath = tempDir.resolve("build_cache.json");
        cacheFile = cachePath.toString().replace('\\', '/');
    }

    @Test
    void unreadableBuildCache_stopsTheRun() throws IOException {
        writeDamagedCache(cachePath);
        CacheFileProcessingError error = assertThrows(CacheFileProcessingError.class,
                () -> new BuildCacheManager().initialize(cacheFile, argFile, false));
        assertCacheFileProcessingError(error, cacheFile, "JsonParseException: ");
    }

    @Test
    void unreadableBuildCache_isIgnoredWhenAsked() throws IOException {
        writeTextFile(cachePath, "{\"arg_file_mtime\": ");
        BuildCacheManager cacheManager = new BuildCacheManager();
        cacheManager.initialize(cacheFile, argFile, true);
        assertTrue(cacheManager.getForceAll(Collections.emptyList()));
    }
}
