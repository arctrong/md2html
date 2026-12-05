package world.md2html.utils;

/**
 * A cache file could not be read or processed. The file may be damaged, or it may be a bug,
 * so the stack trace is shown.
 */
public class CacheFileProcessingError extends AppError {

    public CacheFileProcessingError(String cacheFile, Throwable cause) {
        super("Error processing cache file '" + cacheFile + "': " +
                cause.getClass().getSimpleName() + ": " + oneLine(cause.getMessage()) +
                ". You can safely delete the file, or run with -f; either way all pages are " +
                "rebuilt.", cause);
    }

    private static String oneLine(String text) {
        return String.valueOf(text).replaceAll("\\s*\\R\\s*", " ");
    }
}
