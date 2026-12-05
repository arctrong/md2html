package world.md2html.utils;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.JsonNode;
import lombok.experimental.UtilityClass;

import java.io.File;

import static world.md2html.utils.JsonUtils.OBJECT_MAPPER;

@UtilityClass
public class CacheFileUtils {

    /**
     * Reads a JSON cache file. Such files are written by the program, so no content validation
     * is reasonable here. Just the simplest possible checks are done.
     */
    public static <T> T readCacheFile(String cacheFile, Class<T> type) {
        return readCacheFile(cacheFile, OBJECT_MAPPER.constructType(type));
    }

    public static <T> T readCacheFile(String cacheFile, TypeReference<T> type) {
        return readCacheFile(cacheFile, OBJECT_MAPPER.constructType(type));
    }

    private static <T> T readCacheFile(String cacheFile, JavaType type) {
        try {
            JsonNode data = OBJECT_MAPPER.readValue(new File(cacheFile), JsonNode.class);
            if (!data.isObject()) {
                throw new IllegalArgumentException("not a JSON object at the top level");
            }
            return OBJECT_MAPPER.readerFor(type).readValue(data);
        } catch (Exception e) {
            throw new CacheFileProcessingError(cacheFile, e);
        }
    }

}
