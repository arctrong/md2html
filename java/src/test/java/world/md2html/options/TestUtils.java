package world.md2html.options;

import world.md2html.ArgumentsHelper;
import world.md2html.BuildContext;
import world.md2html.buildcache.BuildCacheManager;
import world.md2html.options.argfile.ArgFileParseException;
import world.md2html.options.model.ArgFile;
import world.md2html.options.model.CliOptions;
import world.md2html.options.model.raw.ArgFileRaw;

import static world.md2html.options.argfile.ArgFileParsingHelper.readArgumentFileNode;
import static world.md2html.options.argfile.PluginHelper.feedPluginsWithAppData;

public class TestUtils {

    public static BuildContext buildContextForTest() {
        return buildContextForTest(false);
    }

    public static BuildContext buildContextForTest(boolean fullRebuild) {
        return new BuildContext(new BuildCacheManager(), fullRebuild);
    }

    public static ArgFile parseArgumentFile(String argFileString, CliOptions cliOptions)
            throws ArgFileParseException {
        return parseArgumentFile(argFileString, cliOptions, buildContextForTest());
    }

    public static ArgFile parseArgumentFile(String argFileString, CliOptions cliOptions,
            BuildContext buildContext) throws ArgFileParseException {
        ArgFileRaw argFileRaw = readArgumentFileNode(argFileString);
        ArgFile argFile = ArgumentsHelper.parseArgumentFile(argFileRaw, cliOptions);
        feedPluginsWithAppData(argFile, buildContext);
        return argFile;
    }
}
