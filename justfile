app := "/Applications/smallcast.app"
staged := "/Applications/.smallcast.new"
built := justfile_directory() / "native/app/build/smallcast.app"

default: install

# Build, sign and verify the app in native/app/build.
build:
    native/app/bundle.sh

# Build the app and put it in /Applications, in place of the one there.
install: build
    #!/bin/sh
    set -eu
    trap 'rm -rf "{{staged}}"' EXIT
    rm -rf "{{staged}}"
    cp -R "{{built}}" "{{staged}}"
    codesign --verify --strict "{{staged}}"
    "{{just_executable()}}" --justfile "{{justfile()}}" quit
    rm -rf "{{app}}"
    mv "{{staged}}" "{{app}}"
    # A second bundle with the same id would leave macOS two smallcasts to choose from.
    rm -rf "{{built}}"
    echo "installed {{app}}"
    echo "Start it with: open {{app}}"

# Remove the app from /Applications. The data folder stays.
uninstall: quit
    rm -rf "{{app}}"
    @echo "removed {{app}}"

# By path, as the old app and this one have executables of different names.
[private]
quit:
    #!/bin/sh
    running='^/Applications/smallcast\.app/'
    pkill -f "$running" || exit 0
    for _ in $(seq 50); do
      pgrep -f "$running" > /dev/null || exit 0
      sleep 0.1
    done
    echo "smallcast is still running, so nothing was changed" >&2
    exit 1
