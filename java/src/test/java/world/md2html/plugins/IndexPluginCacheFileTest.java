package world.md2html.plugins;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import world.md2html.BuildContext;
import world.md2html.options.argfile.ArgFileParseException;
import world.md2html.options.model.CliOptions;
import world.md2html.utils.CacheFileProcessingError;

import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static world.md2html.options.TestUtils.buildContextForTest;
import static world.md2html.options.TestUtils.parseArgumentFile;
import static world.md2html.testutils.TestUtils.assertCacheFileProcessingError;
import static world.md2html.testutils.TestUtils.writeDamagedCache;
import static world.md2html.testutils.TestUtils.writeTextFile;

class IndexPluginCacheFileTest {

    private static final CliOptions DUMMY_CLI_OPTIONS = CliOptions.builder().build();

    @TempDir
    Path tempDir;

    private Path cachePath;
    private String cacheFile;

    @BeforeEach
    void setUp() {
        cachePath = tempDir.resolve("index_cache.json");
        cacheFile = cachePath.toString().replace('\\', '/');
    }

    private void parse(BuildContext buildContext) throws ArgFileParseException {
        parseArgumentFile("{\"documents\": [{\"input\": \"page.txt\"}], \"plugins\": " +
                "{\"index\": {\"index\": {\"output\": \"index_page.html\", " +
                "\"index-cache\": \"" + cacheFile + "\"}}}}", DUMMY_CLI_OPTIONS, buildContext);
    }

    @Test
    void validCache_isRead() throws Exception {
        writeTextFile(cachePath,
                "{\"page.html\": [{\"entry\": \"e\", \"link\": \"l\", \"title\": \"t\"}]}");
        BuildContext buildContext = buildContextForTest();
        parse(buildContext);
        assertFalse(buildContext.isFullRebuild());
    }

    @Test
    void damagedCache_givesCacheFileProcessingError() throws Exception {
        writeDamagedCache(cachePath);
        CacheFileProcessingError error = assertThrows(CacheFileProcessingError.class,
                () -> parse(buildContextForTest()));
        assertCacheFileProcessingError(error, cacheFile, "JsonParseException: ");
    }

    @Test
    void fullRebuild_doesNotReadTheCache() throws Exception {
        writeDamagedCache(cachePath);
        parse(buildContextForTest(true));
    }

    @Test
    void missingCache_requestsFullRebuild() throws Exception {
        BuildContext buildContext = buildContextForTest();
        parse(buildContext);
        assertTrue(buildContext.isFullRebuild());
    }
}
