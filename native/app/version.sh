#!/bin/sh
sed -n 's/^    version: "\(.*\)"$/\1/p' "$(dirname "$0")/package.blood"
