package world.md2html;

import lombok.Getter;
import world.md2html.buildcache.BuildCacheManager;
import world.md2html.utils.Logging;

import java.util.logging.Logger;

@Getter
public class BuildContext {

    private static final Logger log = Logging.getLogger();

    private final BuildCacheManager buildCache;
    // Every document is rebuilt in this run.
    private boolean fullRebuild;

    public BuildContext(BuildCacheManager buildCache, boolean fullRebuild) {
        this.buildCache = buildCache;
        this.fullRebuild = fullRebuild;
    }

    public void requestFullRebuild(String reason) {
        log.info(reason + " - all documents will be regenerated");
        fullRebuild = true;
    }
}
