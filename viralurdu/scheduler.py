from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from .config import C
from .pipeline import run
def start():
    s=BlockingScheduler(timezone=C["timezone"])
    s.add_job(run,CronTrigger(hour=9,minute=0),kwargs={"dry_run":False},id="morning",max_instances=1)
    s.add_job(run,CronTrigger(hour=17,minute=0),kwargs={"dry_run":False},id="evening",max_instances=1)
    print("ViralUrdu AI scheduled for 09:00 and 17:00",C["timezone"]); s.start()
