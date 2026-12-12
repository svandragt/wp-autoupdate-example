<?php
// Settings come from environment variables. The defaults suit the local test site.
$env  = static fn( string $name, string $default = '' ) => getenv( $name ) ?: $default;
$flag = static fn( string $name ) => filter_var( getenv( $name ), FILTER_VALIDATE_BOOLEAN );

$home = rtrim( $env( 'WP_HOME', 'http://localhost:8080' ), '/' );

define( 'DB_NAME', $env( 'DB_NAME', 'wordpress' ) );
define( 'DB_USER', $env( 'DB_USER', 'root' ) );
define( 'DB_PASSWORD', $env( 'DB_PASSWORD' ) );
define( 'DB_HOST', $env( 'DB_HOST', '127.0.0.1' ) );
define( 'DB_CHARSET', 'utf8mb4' );
define( 'DB_COLLATE', '' );
$table_prefix = 'wp_';

// Generate values at https://api.wordpress.org/secret-key/1.1/salt/
// Public default keys would let anyone forge login cookies, so only the local test site may use them.
foreach ( array( 'AUTH_KEY', 'SECURE_AUTH_KEY', 'LOGGED_IN_KEY', 'NONCE_KEY', 'AUTH_SALT', 'SECURE_AUTH_SALT', 'LOGGED_IN_SALT', 'NONCE_SALT' ) as $name ) {
	if ( ! getenv( $name ) && 'local' !== getenv( 'WP_ENVIRONMENT_TYPE' ) ) {
		error_log( "Set the $name environment variable." );
		http_response_code( 500 );
		exit( 1 );
	}
	define( $name, $env( $name, 'insecure-default-' . $name ) );
}

// Core lives in wp/ and content in wp-content/, both next to this file.
define( 'WP_HOME', $home );
define( 'WP_SITEURL', $home . '/wp' );
define( 'WP_CONTENT_DIR', __DIR__ . '/wp-content' );
define( 'WP_CONTENT_URL', $home . '/wp-content' );

// Composer and git are the only way code changes: WordPress cannot update itself or install and edit files.
define( 'DISALLOW_FILE_MODS', true );
define( 'AUTOMATIC_UPDATER_DISABLED', true );

// Network installation temporarily overrides this default.
$mode = getenv( 'WP_MULTISITE' );
if ( ! in_array( $mode, array( false, 'true', '1', 'false', '0' ), true ) ) {
    error_log( 'WP_MULTISITE must be true or false.' );
    http_response_code( 500 );
    exit( 1 );
}
if ( false === $mode || $flag( 'WP_MULTISITE' ) ) {
	$url = parse_url( $home );
	define( 'MULTISITE', true );
	define( 'SUBDOMAIN_INSTALL', false );
	define( 'DOMAIN_CURRENT_SITE', $url['host'] . ( isset( $url['port'] ) ? ':' . $url['port'] : '' ) );
	define( 'PATH_CURRENT_SITE', '/' );
	define( 'SITE_ID_CURRENT_SITE', 1 );
	define( 'BLOG_ID_CURRENT_SITE', 1 );
}

if ( $flag( 'WP_DEBUG' ) ) {
	define( 'WP_DEBUG', true );
	define( 'WP_DEBUG_LOG', true );
	define( 'WP_DEBUG_DISPLAY', false );
}

if ( ! defined( 'ABSPATH' ) ) {
	define( 'ABSPATH', __DIR__ . '/wp/' );
}
require_once ABSPATH . 'wp-settings.php';
