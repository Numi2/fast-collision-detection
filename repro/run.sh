#!/bin/bash
set -euo pipefail
cd "${1:?Pass the build directory}/bin"
out="${OUT:-$PWD/results}"
mkdir -p "$out"
run() {
 local label=$1
 shift
 env "$@" "$out/$label.json" > "$out/$label.log"
}
run exact MODE=equal ARMS=base,speed SCENES=all OFFSETS=0,64,-64 STRIDES=1,2 ./Replay
run unions MODE=union ARMS=baseRoom,swept,base SCENES=all MOTION=1 OFFSETS=0,0.0625,64 STRIDES=1,2 ./Replay
run speedtim MODE=time ARMS=base,speed SCENES=32K REPS=53 OFFSETS=0,64 STRIDES=1,2 ./Replay
run swtime MODE=time ARMS=base,swept,baseRoom SCENES=32K REPS=35 OFFSETS=0,0.0625,64 STRIDES=2 MOTION=1 ./Replay
run controls MODE=time ARMS=base,speed,swept SCENES=all REPS=41 OFFSETS=0 STRIDES=1,2 ./Replay
run oracle MODE=quality ARMS=base,swept,baseRoom SCENES=all OFFSETS=0,0.0625 MOTION=1 STRIDES=2 ./Replay
run fastoracle MODE=quality ARMS=base,swept,baseRoom SCENES=32K OFFSETS=64 MOTION=1 STRIDES=2 ./Replay
for m in Original LeafSpeed FastCollision;do run stock-$m ./Score$m --json; done
run partial MODE=union ARMS=baseRoom,swept SCENES=32K OFFSETS=0.125,64 STRIDES=3 MOTION=1 TOPK=12 ./Replay
run mixed MODE=union ARMS=baseRoom,swept SCENES=12K OFFSETS=0.0625 STRIDES=2 MOTION=1 TOPK=5 ./Replay
run moving-equal MODE=equal ARMS=baseRoom,speedRoom SCENES=all OFFSETS=0.0625,64 STRIDES=1,2 MOTION=1 ./Replay
run finalunion MODE=union ARMS=baseRoom,swept SCENES=32K OFFSETS=0,0.0625,64 STRIDES=1,2 MOTION=1 ./Replay
run life MODE=life ARMS=base,speed SCENES=32K STRIDES=1,2 OFFSETS=0,64 REPS=17 ./Replay
run sweplife MODE=life ARMS=base,swept SCENES=32K STRIDES=2 OFFSETS=0,0.0625 REPS=15 MOTION=1 ./Replay
