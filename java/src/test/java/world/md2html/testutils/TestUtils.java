package world.md2html.testutils;

import world.md2html.utils.CacheFileProcessingError;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.AbstractMap.SimpleEntry;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class TestUtils {

    public static final List<Map.Entry<String, String>> DAMAGED_JSON_TEXTS = Arrays.asList(
            new SimpleEntry<>("truncated", "{\"foo\": [{\"input_file\": \"ref.txt\", \"outp"),
            new SimpleEntry<>("empty", ""),
            new SimpleEntry<>("merge conflict",
                    "<<<<<<< HEAD\n{}\n=======\n{}\n>>>>>>> other\n"));

    private TestUtils() {
    }

    public static String writeTextFile(Path path, String text) throws IOException {
        Files.write(path, text.getBytes(StandardCharsets.UTF_8));
        return path.toString().replace('\\', '/');
    }

    public static void writeDamagedCache(Path path) throws IOException {
        writeTextFile(path, "incorrect JSON content");
    }

    public static void assertCacheFileProcessingError(CacheFileProcessingError error,
            String cacheFile, String causePart) {
        assertNotNull(error.getCause());
        String message = error.getMessage();
        assertTrue(message.startsWith("Error processing cache file '" + cacheFile + "': "),
                message);
        assertTrue(message.contains(causePart), message);
        assertFalse(message.contains("\n"), message);
        assertTrue(message.endsWith(". You can safely delete the file, or run with -f; " +
                "either way all pages are rebuilt."), message);
    }

    public static String relativeToCurrentDir(Path path) {
        String result = Paths.get("").toAbsolutePath().relativize(path).toString()
                .replace("\\", "/");
        if (result.isEmpty() || result.equals("./") || result.equals(".")) {
            return "";
        } else if (result.endsWith("/")) {
            return result;
        } else {
            return result + "/";
        }
    }

}
