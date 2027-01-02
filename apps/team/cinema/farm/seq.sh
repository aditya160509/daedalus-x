#!/bin/bash
# seq.sh: several "program wide samples shot@t..." orders, one line each on stdin, one after the other
cd "$(dirname "$0")"; while read -r line; do ./r.sh $line; done
