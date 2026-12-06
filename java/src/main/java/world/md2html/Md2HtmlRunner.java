package world.md2html;

import world.md2html.buildcache.BuildCacheManager;
import world.md2html.options.argfile.ArgFileParseException;
import world.md2html.options.cli.CliArgumentsException;
import world.md2html.options.cli.CliParser;
import world.md2html.options.model.ArgFile;
import world.md2html.options.model.CliOptions;
import world.md2html.options.model.Document;
import world.md2html.options.model.raw.ArgFileRaw;
import world.md2html.pagemetadata.DeferredPage;
import world.md2html.pagemetadata.PageMetadataHandlersWrapper;
import world.md2html.plugins.Md2HtmlPlugin;
import world.md2html.utils.AppError;
import world.md2html.utils.Logging;
import world.md2html.utils.UserError;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Paths;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.logging.Level;
import java.util.logging.Logger;

import static world.md2html.options.argfile.ArgFileParsingHelper.readArgumentFileNode;
import static world.md2html.options.argfile.PluginHelper.feedPluginsWithAppData;
import static world.md2html.utils.Utils.formatNanoSeconds;
import static world.md2html.utils.Utils.readStringFromCommentedFile;

public class Md2HtmlRunner {

    private static final Logger log = Logging.getLogger();

    public static void main(String[] args) throws Exception {
        try {
            execute(args);
        } catch (AppError e) {
            if (e.isShowStackTrace()) {
                e.printStackTrace();
                System.err.flush();
            }
            System.out.println(e.getMessage());
            System.exit(1);
        }
    }

    private static void execute(String[] args) throws IOException {
        long start = System.nanoTime();

        String usage = "java " + Md2Html.class.getSimpleName();
        CliOptions cliOptions;
        try {
            cliOptions = new CliParser(usage).parse(args);
        } catch (CliArgumentsException e) {
            throw new UserError(e.getPrintText());
        }

        String argumentFileString;
        String argumentFile = cliOptions.getArgumentFile();
        if (argumentFile == null) {
            argumentFileString =
                    "{\"documents\": [{}], \n" +
                    // When run without argument file, need to implicitly add
                    // plugin for page title extraction from the source text.
                    "\"plugins\": {\"page-variables\": \n" +
                    "    {\"VARIABLES\": {\"only-at-page-start\": true}}} \n" +
                    "}";
        } else {
            try {
                argumentFileString = readStringFromCommentedFile(Paths.get(argumentFile),
                        "#", StandardCharsets.UTF_8);
            } catch (IOException e) {
                throw new UserError("Error reading argument file '" + argumentFile + "': " +
                        e.getClass().getSimpleName() + ": " + e.getMessage());
            }
        }

        ArgFile argFile;
        try {
            ArgFileRaw argFileRaw = readArgumentFileNode(argumentFileString);
            argFile = ArgumentsHelper.parseArgumentFile(argFileRaw, cliOptions);
        } catch (ArgFileParseException e) {
            throw new UserError("Error parsing argument file '" + argumentFile + "': " +
                    e.getMessage());
        }

        Logging.init(argFile.getOptions().isVerbose());

        BuildContext buildContext = createBuildContext(argFile, argumentFile);
        feedPluginsWithAppData(argFile, buildContext);
        if (buildContext.isFullRebuild()) {
            for (Document doc : argFile.getDocuments()) {
                doc.setForce(true);
            }
        }
        BuildCacheManager buildCache = buildContext.getBuildCache();

        PageMetadataHandlersWrapper metadataHandlersWrapper =
                PageMetadataHandlersWrapper.fromPlugins(argFile.getPlugins());

        Map<String, DeferredPage> deferredPages = new LinkedHashMap<>();

        for (Document doc : argFile.getDocuments()) {
            try {
                Md2Html.execute(doc, argFile.getPlugins(), metadataHandlersWrapper,
                        argFile.getOptions(), deferredPages, buildCache);
            } catch(UserError ue) {
                throw new UserError("Error processing input file '" + doc.getInput() +
                        "': " + ue.getClass().getSimpleName() + ": " + ue.getMessage());
            }
        }

        if (!deferredPages.isEmpty()) {
            try {
                Md2Html.executePhase2(deferredPages, argFile.getPlugins(), metadataHandlersWrapper);
            } catch (UserError ue) {
                throw new UserError(ue.getMessage());
            }
        }

        for (Md2HtmlPlugin plugin : argFile.getPlugins()) {
            try {
                plugin.finalizePlugin();
            } catch (UserError ue) {
                throw new UserError("Error executing finalization action in plugin '" +
                        plugin.getClass().getSimpleName() + "': " + ue.getMessage());
            }
        }

        if (argFile.getOptions().getCacheFile() != null) {
            try {
                buildCache.deleteObsoleteFiles();
                buildCache.saveBuildCache();
            } catch (IOException e) {
                throw new UserError("Error saving build cache: " + e.getMessage());
            }
        }

        if (log.isLoggable(Level.INFO)) {
            long end = System.nanoTime();
            log.info("Finished in: " + formatNanoSeconds(end - start));
        }
    }

    static BuildContext createBuildContext(ArgFile argFile, String argumentFile)
            throws IOException {
        boolean fullRebuild = argFile.getDocuments().stream().allMatch(Document::isForce);
        BuildCacheManager buildCache = new BuildCacheManager();
        String cacheFile = argFile.getOptions().getCacheFile();
        if (cacheFile != null) {
            if (argumentFile == null) {
                throw new UserError("A build cache requires an argument file: " +
                        "the cache tracks its changes.");
            }
            buildCache.initialize(cacheFile, argumentFile, fullRebuild);
            if (buildCache.getForceAll(argFile.getDocuments())) {
                fullRebuild = true;
            }
        }
        return new BuildContext(buildCache, fullRebuild);
    }
}
