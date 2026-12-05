package world.md2html.buildcache;

import world.md2html.options.model.Document;
import world.md2html.utils.CacheFileProcessingError;
import world.md2html.utils.Logging;
import world.md2html.utils.Utils;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.logging.Level;
import java.util.logging.Logger;

import static world.md2html.utils.CacheFileUtils.readCacheFile;
import static world.md2html.utils.JsonUtils.OBJECT_WRITER;

public class BuildCacheManager {

    private static final Logger log = Logging.getLogger();

    private BuildCache previousCache;
    private BuildCache currentCache;
    private double currentArgFileMTime = -1.0;
    private String buildCacheFile = "";
    private boolean buildCacheFileExistedOnStart = true;

    private boolean isDisabled() {
        return previousCache == null;
    }

    /**
     * @param ignoreDamaged when every document is rebuilt anyway (e.g. `-f`), a build cache that
     *                      cannot be read is logged and ignored instead of stopping the run.
     */
    public void initialize(String buildCacheFile, String argumentFile, boolean ignoreDamaged)
            throws IOException {
        currentArgFileMTime = Utils.pythonLikeFileMTime(Paths.get(argumentFile));
        this.buildCacheFile = buildCacheFile;
        Path buildCacheFilePath = Paths.get(buildCacheFile);

        BuildCache readCache = null;
        if (Files.exists(buildCacheFilePath)) {
            try {
                readCache = readCacheFile(buildCacheFile, BuildCache.class);
            } catch (CacheFileProcessingError e) {
                if (!ignoreDamaged) {
                    throw e;
                }
                Throwable cause = e.getCause();
                log.info("Build cache file '" + buildCacheFile + "' could not be read and was " +
                        "ignored (" + cause.getClass().getSimpleName() + ": " +
                        cause.getMessage() + "). Output files of removed pages are not deleted " +
                        "in this run; to clean them up, delete all generated files and rebuild.");
            }
        } else {
            log.info("Build cache file does not exist - all documents will be regenerated");
        }
        if (readCache != null) {
            this.previousCache = readCache;
        } else {
            this.previousCache = getEmptyBuildCache(this.currentArgFileMTime);
            this.buildCacheFileExistedOnStart = false;
        }
        this.currentCache = getEmptyBuildCache(this.currentArgFileMTime);
    }

    public boolean getForceAll(List<Document> documents) {
        boolean forceAll = !buildCacheFileExistedOnStart;

        if (currentArgFileMTime > previousCache.getArgFileMtime()) {
            forceAll = true;
            log.info("Argument file changed - all documents will be regenerated");
        }

        Map<String, PrimaryDocumentInfo> prevDocuments = previousCache.getPrimaryDocuments();
        Map<String, Document> newDocuments = new LinkedHashMap<>();
        for (Document doc : documents) {
            newDocuments.put(doc.getInput(), doc);
        }
        Set<String> removedInputFiles = new LinkedHashSet<>(prevDocuments.keySet());

        for (String inputFile : prevDocuments.keySet()) {
            newDocuments.remove(inputFile);
        }
        for (Document document : documents) {
            removedInputFiles.remove(document.getInput());
        }

        if (!newDocuments.isEmpty()) {
            forceAll = true;
            if (log.isLoggable(Level.INFO)) {
                log.info("New source files appeared - all documents will be regenerated");
            }
        }
        if (!removedInputFiles.isEmpty()) {
            forceAll = true;
            if (log.isLoggable(Level.INFO)) {
                log.info("Some source files deleted - all documents will be regenerated");
            }
        }

        return forceAll;
    }

    public void recordDependency(String inputFile, String dependencyPath) {
        if (isDisabled()) {
            return;
        }
        PrimaryDocumentInfo doc = currentCache.getPrimaryDocuments().computeIfAbsent(inputFile,
                (k) -> PrimaryDocumentInfo.builder().outputFile("").build());
        doc.getDependencies().add(dependencyPath);
    }

    public boolean hasStaleDependencies(String inputFile, double outputMtime) {
        if (isDisabled()) {
            return false;
        }

        PrimaryDocumentInfo prevDoc = previousCache.getPrimaryDocuments().get(inputFile);
        if (prevDoc == null) {
            return true;
        }

        for (String dep : prevDoc.getDependencies()) {
            try {
                if (Utils.pythonLikeFileMTime(Paths.get(dep)) > outputMtime) {
                    if (log.isLoggable(Level.INFO)) {
                        log.info("Dependency changed: " + dep);
                    }
                    return true;
                }
            } catch (IOException e) {
                if (log.isLoggable(Level.INFO)) {
                    log.info("ERROR: Dependency missing or unreadable: " + dep);
                }
                return true;
            }
        }
        return false;
    }

    public void recordPrimaryDocument(String inputFile, String outputFile, boolean skipped) {
        if (isDisabled()) {
            return;
        }
        PrimaryDocumentInfo newDoc = currentCache.getPrimaryDocuments().computeIfAbsent(inputFile,
                (k) -> PrimaryDocumentInfo.builder().outputFile(outputFile).build());
        newDoc.setOutputFile(outputFile);
        if (skipped) {
            PrimaryDocumentInfo oldDoc = previousCache.getPrimaryDocuments().get(inputFile);
            if (oldDoc != null) {
                if (oldDoc.getDerivedDocuments() != null) {
                    newDoc.getDerivedDocuments().addAll(oldDoc.getDerivedDocuments());
                }
                if (oldDoc.getDependencies() != null) {
                    newDoc.getDependencies().addAll(oldDoc.getDependencies());
                }
            }
        }
    }

    public void recordDerivedDocumentForPrimary(String primaryInput, String derivedOutput) {
        if (isDisabled()) {
            return;
        }
        PrimaryDocumentInfo newDoc =
                currentCache.getPrimaryDocuments().computeIfAbsent(primaryInput,
                        (k) -> PrimaryDocumentInfo.builder().outputFile("").build());
        newDoc.getDerivedDocuments().add(derivedOutput);
    }

    public void recordStandaloneDerivedDocument(String derivedOutput) {
        if (isDisabled()) {
            return;
        }
        currentCache.getStandaloneDerivedDocuments().add(derivedOutput);
    }

    public void deleteObsoleteFiles() throws IOException {
        if (isDisabled()) {
            return;
        }

        Set<String> newPrimaryOutputs = new HashSet<>();
        Set<String> newDerivedOutputs = new HashSet<>();
        for (PrimaryDocumentInfo docInfo : currentCache.getPrimaryDocuments().values()) {
            newPrimaryOutputs.add(docInfo.getOutputFile());
            newDerivedOutputs.addAll(docInfo.getDerivedDocuments());
        }

        Set<String> oldDerivedOutputs = new HashSet<>();
        for (PrimaryDocumentInfo prevDocInfo : previousCache.getPrimaryDocuments().values()) {
            if (prevDocInfo.getDerivedDocuments() != null) {
                oldDerivedOutputs.addAll(prevDocInfo.getDerivedDocuments());
            }
            String outputFile = prevDocInfo.getOutputFile();
            if (!newPrimaryOutputs.contains(outputFile)) {
                if (deleteFileIfExists(outputFile) && log.isLoggable(Level.INFO)) {
                    log.info("Unused primary file deleted: " + outputFile);
                }
            }
        }

        for (String oldDerivedOutput : oldDerivedOutputs) {
            if (!newDerivedOutputs.contains(oldDerivedOutput)) {
                if (deleteFileIfExists(oldDerivedOutput) && log.isLoggable(Level.INFO)) {
                    log.info("Obsolete derived file deleted: " + oldDerivedOutput);
                }
            }
        }

        if (previousCache.getStandaloneDerivedDocuments() != null) {
            Set<String> newStandaloneFiles = currentCache.getStandaloneDerivedDocuments();
            for (String oldStandaloneFile : previousCache.getStandaloneDerivedDocuments()) {
                if (!newStandaloneFiles.contains(oldStandaloneFile)) {
                    if (deleteFileIfExists(oldStandaloneFile) && log.isLoggable(Level.INFO)) {
                        log.info("Obsolete standalone derived file deleted: " + oldStandaloneFile);
                    }
                }
            }
        }
    }

    private boolean deleteFileIfExists(String file) throws IOException {
        Path path = Paths.get(file);
        if (Files.exists(path)) {
            Files.delete(path);
            return true;
        } else {
            return false;
        }
    }

    public void saveBuildCache() throws IOException {
        if (isDisabled()) {
            return;
        }
        OBJECT_WRITER.writeValue(Paths.get(buildCacheFile).toFile(), currentCache);
        if (log.isLoggable(Level.INFO)) {
            log.info("Build cache saved: " + buildCacheFile);
        }
    }

    private BuildCache getEmptyBuildCache(double argFileMtime) {
        return BuildCache.builder().argFileMtime(argFileMtime).build();
    }
}
