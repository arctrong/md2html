package world.md2html;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static world.md2html.options.TestUtils.buildContextForTest;

class BuildContextTest {

    @Test
    void requestFullRebuild_setsTheFlag() {
        BuildContext buildContext = buildContextForTest();
        buildContext.requestFullRebuild("Some reason");
        assertTrue(buildContext.isFullRebuild());
    }
}
