#!/usr/bin/env bash
# Run in a disposable docker-room container. Mount input read-only at /input.
source /opt/openfoam13/etc/bashrc || exit 1
set -eo pipefail
export LC_ALL=C
if (( $# == 0 )); then set -- 1 2 4 8; fi
sample_rss() {
    while kill -0 "$1" 2>/dev/null; do
        awk '/^Name:/{active=($2=="foamRun" || $2=="mpirun" || $2=="decomposePar")}
             active && /^VmRSS:/ {rss+=$2}
             END{print rss+0}' /proc/[0-9]*/status 2>/dev/null || :
        sleep 0.5
    done
}
measure() {
    local label=$1
    shift
    local start=$EPOCHREALTIME code=0
    "$@" > "$dir/$label.log" 2>&1 &
    local pid=$!
    sample_rss "$pid" > "$dir/$label.rss" &
    local sampler=$!
    wait "$pid" || code=$?
    local end=$EPOCHREALTIME
    wait "$sampler"
    if (( code )); then tail -40 "$dir/$label.log"; return "$code"; fi
    awk -v a="$start" -v b="$end" -v label="$label" '
        $1>max {max=$1} END {printf "%s wall=%.3fs peakRSS=%.1fMiB\n",label,b-a,max/1024}
    ' "$dir/$label.rss" | tee -a "$dir/summary"
}
for ranks in "$@"; do
    case "$ranks" in 1|2|4|6|8) ;; *) exit 2 ;; esac
    dir=/results/np$ranks
    mkdir "$dir"
    echo "Starting $ranks" | tee "$dir/summary"
    cd "$(mktemp -d)"
    cp -r /input/{0,constant,system} .
    sed -i -E 's/^endTime .*/endTime 12;/;s/^writeInterval .*/writeInterval 100;/' system/controlDict
    if (( ranks == 1 )); then
        measure solve foamRun
    else
        sed -i -E "s/^numberOfSubdomains .*/numberOfSubdomains $ranks;/;s/^method .*/method scotch;/" system/decomposeParDict
        measure split decomposePar
        measure solve mpirun --oversubscribe --bind-to none -np "$ranks" foamRun -parallel
    fi
    grep -q '^End' "$dir/solve.log"
    awk '/^ExecutionTime =/ {n++; if(n==2) warm=$7; last=$7}
         END {if(n!=12)exit 1;printf "clock=%ds warmup=%ds mean=%.2fs/iteration\n",last,warm,(last-warm)/10}' "$dir/solve.log" | tee -a "$dir/summary"
    cp -r postProcessing "$dir/"
done
