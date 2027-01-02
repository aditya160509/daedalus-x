#!/bin/bash
a=(); for x in "$@"; do case "$x" in -ldispatch|-lBlocksRuntime) ;; *) a+=("$x");; esac; done
clang -pthread -I"$(dirname "$0")" "${a[@]}"
