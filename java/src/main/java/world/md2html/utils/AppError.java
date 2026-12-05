package world.md2html.utils;

/**
 * An error that the application raises on purpose and reports in a controlled way.
 */
public class AppError extends RuntimeException {

    private final boolean showStackTrace;

    public AppError(String message) {
        this(message, true);
    }

    public AppError(String message, boolean showStackTrace) {
        super(message);
        this.showStackTrace = showStackTrace;
    }

    public boolean isShowStackTrace() {
        return showStackTrace;
    }

}
