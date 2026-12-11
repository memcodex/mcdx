<?php
/**
 * Plugin Name: Cache Cloudflare (mcdx)
 * Description: Quando un contenuto cambia chiede al server di svuotare la cache Cloudflare del sito (entro un minuto). Pulsante "Svuota cache" nella barra in alto.
 * Version: 1.0
 * Author: Memcodex – https://mcdx.dev
 * License: GPL-2.0-or-later
 * License URI: https://www.gnu.org/licenses/gpl-2.0.html
 */
if (!defined('ABSPATH')) { exit; }

function mcdx_cf_qdir() { return dirname(rtrim(ABSPATH, '/')) . '/tmp/mcdx'; }
function mcdx_cf_purge() { @file_put_contents(mcdx_cf_qdir() . '/cf-purge', (string) time()); }

add_action('transition_post_status', function ($new, $old, $post) {
    if (($new === 'publish' || $old === 'publish') && !wp_is_post_revision($post) && !wp_is_post_autosave($post)) {
        mcdx_cf_purge();
    }
}, 10, 3);
foreach (['deleted_post', 'edited_term', 'delete_term', 'wp_update_nav_menu', 'customize_save_after',
          'switch_theme', 'activated_plugin', 'deactivated_plugin', 'upgrader_process_complete',
          'update_option_sidebars_widgets', 'woocommerce_product_set_stock', 'woocommerce_variation_set_stock'] as $h) {
    add_action($h, 'mcdx_cf_purge');
}
add_action('wp_set_comment_status', function ($id, $status) { if ($status === 'approve') { mcdx_cf_purge(); } }, 10, 2);
add_action('comment_post', function ($id, $approved) { if ($approved === 1) { mcdx_cf_purge(); } }, 10, 2);

add_action('admin_bar_menu', function ($bar) {
    if (!current_user_can('edit_pages')) { return; }
    $q = mcdx_cf_qdir();
    $req = (int) @file_get_contents($q . '/cf-purge');
    $done = (int) @file_get_contents($q . '/cf-purged');
    $bar->add_node(['id' => 'mcdx-cf', 'title' => $req > $done ? 'Cache: svuotamento in corso' : 'Svuota cache',
        'href' => wp_nonce_url(admin_url('admin-post.php?action=mcdx_cf_purge'), 'mcdx_cf_purge')]);
}, 100);
add_action('admin_post_mcdx_cf_purge', function () {
    if (!current_user_can('edit_pages') || !check_admin_referer('mcdx_cf_purge')) { wp_die('Non permesso'); }
    mcdx_cf_purge();
    wp_safe_redirect(wp_get_referer() ?: admin_url());
    exit;
});
