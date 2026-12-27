#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p build tmp results
export TMPDIR="$PWD/tmp"
test "$(g++ -dumpfullversion)" = 13.3.0
for program in sp env graph_checks; do
    g++ -std=c++17 -O3 -Wall -Wextra -Werror "src/$program.cpp" -o "build/$program"
done

