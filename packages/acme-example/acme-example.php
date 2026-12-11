<?php
/**
 * Plugin Name: Acme Example
 * Description: Bespoke plugin. Prints a marker that the smoke test looks for.
 * Version: 1.0.0
 */

add_action(
	'wp_head',
	static function () {
		echo '<meta name="acme-example" content="active">' . "\n";
	}
);
