<?php
// Router for `php -S`. Applies the multisite rewrite rules for core in wp/.
// shortcut: assets under /sub/wp-includes/ are not served, the smoke test never requests them.
$root = dirname( __DIR__ ) . "/public";
$path = parse_url( $_SERVER['REQUEST_URI'], PHP_URL_PATH );

if ( preg_match( "#(?:^|/)(?:private|\\.git)(?:/|$)|(?:^|/)composer\\.(?:json|lock)$#i", rawurldecode( $path ) ) ) {
	http_response_code( 404 );
	exit;
}
if ( is_file( $root . $path ) ) {
	return false;
}

// /sub/wp-login.php and /sub/wp-admin/... run the core file in wp/.
if ( ! str_contains( $path, '..' )
	&& preg_match( '#^/(?:[_0-9a-zA-Z-]+/)?(wp-(?:admin|includes)/.*|[^/]+\.php)$#', $path, $m )
	&& is_file( "$root/wp/$m[1]" ) ) {
	require "$root/wp/$m[1]";
	return true;
}

require $root . '/index.php';
