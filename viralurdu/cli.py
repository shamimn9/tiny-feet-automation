import argparse,json,logging
from .trends import ranked
from .pipeline import run
from .scheduler import start
from .hardware import report
from .audio import voice_status, create_voice_test
from pathlib import Path
def main():
    logging.basicConfig(level=logging.INFO)
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("discover"); r=sub.add_parser("run"); r.add_argument("--dry-run",action="store_true"); r.add_argument("--topic")
    sub.add_parser("schedule"); sub.add_parser("hardware"); sub.add_parser("voice-check"); vt=sub.add_parser("voice-test"); vt.add_argument("--output", default="output/voice-test.wav"); a=p.parse_args()
    if a.cmd=="discover": print(json.dumps(ranked()[:20],ensure_ascii=False,indent=2))
    elif a.cmd=="run": print(json.dumps(run(a.dry_run,a.topic),ensure_ascii=False,indent=2))
    elif a.cmd=="hardware": print(json.dumps(report(),indent=2))
    elif a.cmd=="voice-check": print(json.dumps(voice_status(),indent=2))
    elif a.cmd=="voice-test":
        target=Path(a.output); target.parent.mkdir(parents=True,exist_ok=True)
        print(json.dumps(create_voice_test(target),ensure_ascii=False,indent=2))
    else: start()
if __name__=="__main__": main()
