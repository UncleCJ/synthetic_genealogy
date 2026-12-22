#!/bin/sh
# Mac: double-click. Linux: ./Start.command
# Starts `sg start` (docs/man/start.1.md) with uv, which brings Python and the
# packages. Without uv here it is fetched, once, into .uv/ in this folder.
# Start.cmd is the same for Windows: change both, and the version in both.
UV_VERSION=0.14.0

fail() {
    printf '\n%s\n%s\n\n' "$1" "$2"
    printf 'Enter = stäng / close '
    read -r _
    exit 1
}

cd "$(dirname "$0")" || exit 1
[ -f pyproject.toml ] || fail \
    "Resten av programmet saknas här. Packa upp hela zip-filen och starta därifrån." \
    "The rest of the program is missing here. Unpack the whole zip file and start from there."

UV=
for try in "$(command -v uv)" "$HOME/.local/bin/uv" /opt/homebrew/bin/uv /usr/local/bin/uv; do
    if [ -x "$try" ]; then UV=$try; break; fi
done

if [ -z "$UV" ]; then
    # all of it in this folder: throw the folder away and nothing is left
    export UV_CACHE_DIR="$PWD/.uv/cache" UV_PYTHON_INSTALL_DIR="$PWD/.uv/python"
    UV="$PWD/.uv/uv"
    if [ ! -x "$UV" ]; then
        cat <<TEXT

Första gången hämtas uv (från astral.sh), som sedan hämtar Python och det som
behövs, ungefär 300 megabyte. Allt läggs i den här mappen.

The first time, uv is fetched (from astral.sh); it then fetches Python and what
is needed, about 300 megabytes. All of it goes into this folder.

TEXT
        printf 'Enter = ja / yes, n = nej / no: '
        read -r answer
        case $answer in [nN]*) exit 0 ;; esac
        curl -LsSf "https://astral.sh/uv/$UV_VERSION/install.sh" | UV_UNMANAGED_INSTALL="$PWD/.uv" sh
        [ -x "$UV" ] || fail \
            "Det gick inte att hämta uv. Kontrollera internetanslutningen och försök igen." \
            "uv could not be fetched. Check the internet connection and try again."
    fi
fi

"$UV" run --frozen --no-dev sg start "$@"
case $? in 0|130) exit 0 ;; esac            # 130: stopped by Ctrl-C
fail \
    "Något gick fel. Kopiera texten ovan och mejla den till cj.sveningsson+synthetic@gmail.com" \
    "Something went wrong. Copy the text above and email it to cj.sveningsson+synthetic@gmail.com"
