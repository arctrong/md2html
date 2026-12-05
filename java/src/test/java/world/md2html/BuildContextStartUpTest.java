package world.md2html;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import world.md2html.options.argfile.ArgFileParseException;
import world.md2html.options.model.ArgFile;
import world.md2html.options.model.CliOptions;
import world.md2html.utils.Utils;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static world.md2html.options.argfile.ArgFileParsingHelper.readArgumentFileNode;
import static world.md2html.options.argfile.PluginHelper.feedPluginsWithAppData;
import static world.md2html.testutils.TestUtils.writeDamagedCache;

class BuildContextStartUpTest {

    @TempDir
    Path tempDir;

    private Path argFile;
    private Path buildCacheFile;
    private Path backrefsCacheFile;

    @BeforeEach
    void setUp() throws IOException {
        argFile = Files.write(tempDir.resolve("args.json"), "{}".getBytes(StandardCharsets.UTF_8));
        buildCacheFile = tempDir.resolve("build_cache.json");
        backrefsCacheFile = tempDir.resolve("backrefs_cache.json");
    }

    private ArgFile parseArguments(String documentsJson, boolean force, boolean buildCache,
            String pluginsJson) throws ArgFileParseException {
        String options = buildCache ? "\"options\": {\"cache-file\": \"" +
                buildCacheFile.toString().replace('\\', '/') + "\"}, " : "";
        return ArgumentsHelper.parseArgumentFile(
                readArgumentFileNode("{" + options + "\"documents\": " + documentsJson +
                        ", \"plugins\": " + pluginsJson + "}"),
                CliOptions.builder().force(force).build());
    }

    private BuildContext createBuildContext(String documentsJson, boolean force,
            boolean buildCache) throws IOException, ArgFileParseException {
        ArgFile arguments = parseArguments(documentsJson, force, buildCache, "{}");
        return Md2HtmlRunner.createBuildContext(arguments, argFile.toString());
    }

    private BuildContext startUp(String documentsJson, boolean buildCache)
            throws IOException, ArgFileParseException {
        // Simulates the orchestrator: repeats the start-up sequence of `Md2HtmlRunner` (parse
        // the arguments, create the build context, feed the plugins).
        // TODO Extract the orchestrator from `Md2HtmlRunner` (phase O of the fine-grained
        //  invalidation plan) and use the real one here.
        ArgFile arguments = parseArguments(documentsJson, false, buildCache,
                "{\"back-references\": {\"cache\": \"" +
                        backrefsCacheFile.toString().replace('\\', '/') + "\"}}");
        BuildContext buildContext = Md2HtmlRunner.createBuildContext(arguments,
                argFile.toString());
        feedPluginsWithAppData(arguments, buildContext);
        return buildContext;
    }

    private void writeValidNewerBuildCache(String document) throws IOException {
        double argFileMtime = Utils.pythonLikeFileMTime(argFile) + 1000;
        Files.write(buildCacheFile, ("{\"arg_file_mtime\": " + argFileMtime + ", " +
                "\"primary_documents\": {\"" + document + "\": " +
                "{\"output_file\": \"" + document.replace(".txt", ".html") + "\"}}}")
                .getBytes(StandardCharsets.UTF_8));
    }

    @Test
    void f_isAFullRebuild() throws Exception {
        BuildContext buildContext = createBuildContext(
                "[{\"input\": \"a.txt\"}, {\"input\": \"b.txt\"}]", true, false);
        assertTrue(buildContext.isFullRebuild());
    }

    @Test
    void someDocumentsForced_isNotAFullRebuild() throws Exception {
        BuildContext buildContext = createBuildContext(
                "[{\"input\": \"a.txt\", \"force\": true}, {\"input\": \"b.txt\"}]",
                false, false);
        assertFalse(buildContext.isFullRebuild());
    }

    @Test
    void f_withDamagedBuildCache_succeeds() throws Exception {
        writeDamagedCache(buildCacheFile);
        BuildContext buildContext = createBuildContext(
                "[{\"input\": \"a.txt\"}]", true, true);
        assertTrue(buildContext.isFullRebuild());
    }

    @Test
    void missingBuildCache_isAFullRebuild() throws Exception {
        BuildContext buildContext = createBuildContext(
                "[{\"input\": \"a.txt\"}]", false, true);
        assertTrue(buildContext.isFullRebuild());
    }

    @Test
    void existingBuildCacheAndNothingChanged_isIncremental() throws Exception {
        writeValidNewerBuildCache("a.txt");
        BuildContext buildContext = createBuildContext(
                "[{\"input\": \"a.txt\"}]", false, true);
        assertFalse(buildContext.isFullRebuild());
    }

    @Test
    void pluginSkipsDamagedCache_whenBuildCacheIsMissing() throws Exception {
        writeDamagedCache(backrefsCacheFile);
        BuildContext buildContext = startUp("[{\"input\": \"a.txt\"}]", true);
        assertTrue(buildContext.isFullRebuild());
    }
}
