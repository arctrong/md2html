package world.md2html.plugins;

import com.fasterxml.jackson.core.JsonProcessingException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import world.md2html.BuildContext;
import world.md2html.options.argfile.ArgFileParseException;
import world.md2html.options.model.CliOptions;
import world.md2html.testsupport.SimulateMetadataBuildResult;
import world.md2html.utils.CacheFileProcessingError;

import java.nio.file.Path;
import java.util.AbstractMap.SimpleEntry;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static world.md2html.options.TestUtils.buildContextForTest;
import static world.md2html.testsupport.SimulateMetadataBuild.simulateMetadataBuildFromArgFile;
import static world.md2html.testutils.TestUtils.DAMAGED_JSON_TEXTS;
import static world.md2html.testutils.TestUtils.assertCacheFileProcessingError;
import static world.md2html.testutils.TestUtils.writeDamagedCache;
import static world.md2html.testutils.TestUtils.writeTextFile;

class BackReferencesPluginCacheFileTest {

    private static final CliOptions DUMMY_CLI_OPTIONS = CliOptions.builder().build();

    @TempDir
    Path tempDir;

    private Path cachePath;
    private String cacheFile;

    @BeforeEach
    void setUp() {
        cachePath = tempDir.resolve("backrefs_cache.json");
        cacheFile = cachePath.toString().replace('\\', '/');
    }

    private String argFileStr(boolean withCache) {
        String cacheConfig = withCache ? "\"cache\": \"" + cacheFile + "\"" : "";
        return "{\"documents\": [" +
                "  {\"input\": \"def.txt\", \"output\": \"def.html\"}," +
                "  {\"input\": \"ref1.txt\", \"output\": \"ref1.html\"}," +
                "  {\"input\": \"ref2.txt\", \"output\": \"ref2.html\"}" +
                "], \"plugins\": {\"back-references\": {" + cacheConfig + "}}}";
    }

    private SimulateMetadataBuildResult simulateBuild(boolean withCache,
            List<Map.Entry<Integer, String>> pages, BuildContext buildContext)
            throws ArgFileParseException {
        return simulateMetadataBuildFromArgFile(argFileStr(withCache), pages, DUMMY_CLI_OPTIONS,
                true, buildContext);
    }

    private CacheFileProcessingError damagedCacheError(String text) throws Exception {
        writeTextFile(cachePath, text);
        return assertThrows(CacheFileProcessingError.class, () -> simulateBuild(true,
                Collections.emptyList(), buildContextForTest()), text);
    }

    @Test
    void damagedJson_givesCacheFileProcessingError() throws Exception {
        for (Map.Entry<String, String> damaged : DAMAGED_JSON_TEXTS) {
            CacheFileProcessingError error = damagedCacheError(damaged.getValue());
            assertTrue(error.getCause() instanceof JsonProcessingException, damaged.getKey());
            assertCacheFileProcessingError(error, cacheFile, "Exception: ");
        }
    }

    @Test
    void damagedContent_givesCacheFileProcessingError() throws Exception {
        for (String[] damaged : Arrays.asList(
                new String[]{"[1, 2]", "IllegalArgumentException: not a JSON object"},
                new String[]{"{\"foo\": 5}", "ClassCastException: "},
                new String[]{"{\"foo\": [5]}", "ClassCastException: "},
                new String[]{"{\"foo\": [{\"output_file\": \"ref1.html\", " +
                        "\"anchor_ids\": [\"a\"]}]}",
                        "NoSuchElementException: missing field 'input_file'"},
                new String[]{"{\"foo\": [{\"input_file\": \"ref1.txt\", " +
                        "\"output_file\": \"ref1.html\"}]}",
                        "NoSuchElementException: missing field 'anchor_ids'"})) {
            assertCacheFileProcessingError(damagedCacheError(damaged[0]), cacheFile, damaged[1]);
        }
    }

    @Test
    void fullRebuild_doesNotReadTheCache() throws Exception {
        writeDamagedCache(cachePath);

        SimulateMetadataBuildResult build = simulateBuild(true, Arrays.asList(
                new SimpleEntry<>(1, "See <!--ref foo--> (one)."),
                new SimpleEntry<>(0, "<!--refdef foo Foo display-->")),
                buildContextForTest(true));

        assertEquals(
                "<a name=\"backref_def_foo\"></a><span class=\"ref-def\">[foo]</span> Foo display" +
                        "<sup><a class=\"ref\" href=\"ref1.html#backref_ref_foo\">1</a></sup>",
                build.getOutput().get(0));
    }

    @Test
    void missingConfiguredCache_requestsFullRebuild() throws Exception {
        BuildContext buildContext = buildContextForTest();
        simulateBuild(true, Collections.emptyList(), buildContext);
        assertTrue(buildContext.isFullRebuild());
    }

    @Test
    void cacheNotConfigured_requestsNothing() throws Exception {
        BuildContext buildContext = buildContextForTest();
        simulateBuild(false, Collections.emptyList(), buildContext);
        assertFalse(buildContext.isFullRebuild());
    }
}
