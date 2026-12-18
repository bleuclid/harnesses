#!/bin/bash
# run inside a clean copy of files/ (with the solver's solve.py); $TASK_DIR is the task folder
exec python3 "$TASK_DIR/run_eval.py" "$PWD"
