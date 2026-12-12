# Shared by the disposable installer and smoke tests.
case "${WP_MULTISITE-true}" in
    1|true) export WP_MULTISITE=true; network=(--network); fixture_url=/sub/ ;;
    0|false) export WP_MULTISITE=false; network=(); fixture_url=/ ;;
    *) echo 'WP_MULTISITE must be true or false' >&2; exit 1 ;;
esac
