#!/bin/bash
# Run a command and also show the end of its output as a note on the GitHub run page.
title=$1; shift
"$@" 2>&1 | tee out.txt
code=${PIPESTATUS[0]}
echo "::notice title=$title::$(tail -c 3500 out.txt | tr -d '\r' | sed 's/%/%25/g' | awk '{printf "%s%%0A", $0}')"
exit "$code"
