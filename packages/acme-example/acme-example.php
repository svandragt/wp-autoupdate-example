<?php
/**
 * Plugin Name: Acme Example
 * Description: Bespoke plugin. Prints a marker that the smoke test looks for.
 * Version: 1.0.0
 * License: GPL-2.0-or-later
 */

add_action(
	'wp_head',
	static function () {
		echo '<meta name="acme-example" content="active">' . "\n";
	}
);
