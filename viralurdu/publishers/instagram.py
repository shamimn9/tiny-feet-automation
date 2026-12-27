from .base import Result
def publish(video,script,c):
    if not c["ig_token"] or not c["ig_user"]: return Result(False,"Instagram not configured.")
    return Result(False,"Instagram adapter awaits public media hosting + Meta Reels container/publish flow. See docs/PUBLISHING.md.")
