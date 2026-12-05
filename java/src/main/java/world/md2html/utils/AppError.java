package world.md2html.utils;

import lombok.Getter;

/**
 * An error that the application raises on purpose and reports in a controlled way.
 */
@Getter
public class AppError extends RuntimeException {

    private final boolean showStackTrace;

    public AppError(String message, boolean showStackTrace) {
        super(message);
        this.showStackTrace = showStackTrace;
    }

    public AppError(String message, Throwable cause) {
        super(message, cause);
        this.showStackTrace = true;
    }
}
