from .base import Result
def publish(video,script,c):
    if not c["tt_token"]: return Result(False,"TikTok not configured.")
    return Result(False,"TikTok adapter awaits approved Content Posting API init/upload/status flow. See docs/PUBLISHING.md.")
