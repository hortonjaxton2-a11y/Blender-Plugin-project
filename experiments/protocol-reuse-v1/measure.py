"""Use the frozen timing path, excluding oracle annotations from behavior checks.

The original observer attaches `reference` to its saved calls; it is evidence,
not an output of the protocol. This changes only comparison after the timer.
"""
import argparse

import run


def compact_calls(calls):
    return [{k:v for k,v in call.items() if k not in {'query','result','reference'}} for call in calls]


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',required=True)
    parser.add_argument('--observed',default='observed-active');parser.add_argument('--validated',default='validated-active')
    args=parser.parse_args()
    run.compact=compact_calls
    run.measure(args.run_id,args.observed,args.validated)
