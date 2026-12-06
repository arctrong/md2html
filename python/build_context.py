import logging

from build_cache import BuildCacheManager

logger = logging.getLogger(__name__)


class BuildContext:
    def __init__(self, build_cache: BuildCacheManager, full_rebuild: bool):
        self.build_cache = build_cache
        # Every document is rebuilt in this run.
        self.full_rebuild = full_rebuild

    def request_full_rebuild(self, reason: str):
        logger.info('%s - all documents will be regenerated', reason)
        self.full_rebuild = True
