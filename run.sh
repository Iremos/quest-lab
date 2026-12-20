#!/bin/sh
# 사용: ./run.sh validate <quest.json> <state.json>
cd "$(dirname "$0")" && python3 -I -c "import sys,runpy; sys.path.insert(0,'.'); sys.argv=['qlab']+sys.argv[1:]; runpy.run_module('qlab', run_name='__main__')" "$@"
