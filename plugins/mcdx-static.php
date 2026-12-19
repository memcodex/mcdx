<?php
/**
 * Plugin Name: Pubblicazione statica
 * Description: Pubblica il sito come copia statica sul dominio principale (mcdx). Le modifiche vengono pubblicate da sole dopo qualche minuto; il pulsante nella barra pubblica subito.
 * Version: 1.0
 * Author: Memcodex – https://mcdx.dev
 * License: GPL-2.0-or-later
 * License URI: https://www.gnu.org/licenses/gpl-2.0.html
 */
if (!defined('ABSPATH')) { exit; }
define('MCDX_STATIC_Q', '__QDIR__');
define('MCDX_STATIC_SITE', '__SITE__');
// dati per altri plugin (es. Memcodex Privacy): indirizzo pubblico, dove è servito, servizi del server
define('MCDX_STATIC_URL', '__URL__');
define('MCDX_CDN', '__CDN__');
define('MCDX_MAIL_HOST', '__MAILHOST__');
define('MCDX_PROVIDER', '__PROVIDER__');
define('MCDX_FORMS', '__FORMS__');

/* Modifiche da pubblicare.
   static-dirty: c'è qualcosa da pubblicare (dopo qualche minuto di calma).
   static-urls:  le sole pagine toccate da un contenuto (pubblicazione incrementale, mcdx le rigenera e basta).
   static-remove: pagine tolte (bozza, cestino): mcdx le cancella dalla copia.
   static-full:  modifiche che toccano tutte le pagine (menu, tema, widget, impostazioni): copia completa. */
function mcdx_static_dirty() {
    if (wp_doing_ajax() && !empty($_POST['action']) && $_POST['action'] === 'heartbeat') { return; }
    @file_put_contents(MCDX_STATIC_Q . '/static-dirty', (string) time());
}
function mcdx_static_full() {
    if (wp_doing_ajax() && !empty($_POST['action']) && $_POST['action'] === 'heartbeat') { return; }
    @file_put_contents(MCDX_STATIC_Q . '/static-full', (string) time());
    mcdx_static_dirty();
}
function mcdx_static_queue($urls, $file = 'static-urls') {
    $urls = array_values(array_unique(array_filter((array) $urls, function ($u) { return is_string($u) && preg_match('#^https?://#', $u); })));
    if ($urls) { @file_put_contents(MCDX_STATIC_Q . '/' . $file, implode("\n", $urls) . "\n", FILE_APPEND | LOCK_EX); }
}

/* Elementi per pagina negli archivi del tipo di contenuto (prodotti di WooCommerce o articoli). */
function mcdx_static_per_page($post_type) {
    if ($post_type === 'product' && function_exists('wc_get_default_products_per_row')) {
        return max(1, (int) apply_filters('loop_shop_per_page', wc_get_default_products_per_row() * wc_get_default_product_rows_per_page()));
    }
    return max(1, (int) get_option('posts_per_page', 10));
}

/* Archivio e le sue pagine 2, 3… (fino a 50: oltre, la copia completa notturna). */
function mcdx_static_paged($link, $count, $per) {
    if (!is_string($link) || $link === '') { return array(); }
    $out = array($link);
    $n = min(50, (int) ceil($count / $per));
    for ($i = 2; $i <= $n; $i++) { $out[] = trailingslashit($link) . 'page/' . $i . '/'; }
    return $out;
}

/* Pagine in cui compare un contenuto: la sua, la home, gli archivi del tipo e dei suoi termini (con i genitori). */
function mcdx_static_urls_for($post, $link = null) {
    $post = get_post($post);
    if (!$post || !is_post_type_viewable($post->post_type)) { return array(); }
    $pt = $post->post_type;
    $per = mcdx_static_per_page($pt);
    $u = array($link ? $link : get_permalink($post), home_url('/'));
    $tot = (int) (wp_count_posts($pt)->publish ?? 0);
    if ($pt === 'product' && function_exists('wc_get_page_id') && wc_get_page_id('shop') > 0) {
        $u = array_merge($u, mcdx_static_paged(get_permalink(wc_get_page_id('shop')), $tot, $per));
    } elseif ($pt === 'post' && (int) get_option('page_for_posts')) {
        $u = array_merge($u, mcdx_static_paged(get_permalink((int) get_option('page_for_posts')), $tot, $per));
    } elseif ($pt === 'post') {
        $u = array_merge($u, mcdx_static_paged(home_url('/'), $tot, $per));
    }
    $arch = get_post_type_archive_link($pt);
    if ($arch && $pt !== 'product') { $u = array_merge($u, mcdx_static_paged($arch, $tot, $per)); }
    foreach (get_object_taxonomies($pt) as $tax) {
        if (!is_taxonomy_viewable($tax)) { continue; }
        $terms = wp_get_post_terms($post->ID, $tax);
        if (is_wp_error($terms)) { continue; }
        $ids = array();
        foreach ($terms as $t) { $ids[] = $t->term_id; $ids = array_merge($ids, get_ancestors($t->term_id, $tax, 'taxonomy')); }
        foreach (array_unique($ids) as $tid) {
            $t = get_term($tid, $tax);
            $l = ($t && !is_wp_error($t)) ? get_term_link($t) : '';
            if ($l && !is_wp_error($l)) { $u = array_merge($u, mcdx_static_paged($l, (int) $t->count + 1, $per)); }
        }
    }
    if ($pt === 'post') {
        $u[] = get_author_posts_url((int) $post->post_author);
        $ts = strtotime($post->post_date);
        $u[] = get_year_link((int) date('Y', $ts));
        $u[] = get_month_link((int) date('Y', $ts), (int) date('n', $ts));
    }
    return $u;
}

/* Indirizzo che il contenuto aveva da pubblicato (nel cestino WordPress aggiunge __trashed allo slug). */
function mcdx_static_old_link($post) {
    $p = clone get_post($post);
    $p->post_status = 'publish';
    $p->post_name = preg_replace('/__trashed$/', '', (string) $p->post_name);
    return get_permalink($p);
}

/* Generazione statica e prezzi delle pagine statiche (X-Mcdx-Static): imposte calcolate sul paese del negozio,
   uguali per tutti i visitatori, come vede il sito chi non ha ancora indicato un indirizzo. Senza questo il crawler
   (127.0.0.1, paese sconosciuto) riceverebbe i prezzi senza IVA. */
if (!empty($_SERVER['HTTP_X_MCDX_STATIC'])) {
    add_filter('woocommerce_get_tax_location', function ($loc) {
        if (!function_exists('WC') || !WC()->countries) { return $loc; }
        return array(WC()->countries->get_base_country(), WC()->countries->get_base_state(),
                     WC()->countries->get_base_postcode(), WC()->countries->get_base_city());
    }, 99);
    add_filter('woocommerce_geolocate_ip', function () {
        return function_exists('WC') && WC()->countries ? WC()->countries->get_base_country() : false;
    }, 99);
}

// la copia statica non dice quale versione di WordPress gira sul CMS (pagine, feed, sitemap)
remove_action('wp_head', 'wp_generator');
add_filter('the_generator', '__return_empty_string');

add_action('save_post', function ($id, $post) {
    if (wp_is_post_revision($id) || wp_is_post_autosave($id) || (defined('DOING_AUTOSAVE') && DOING_AUTOSAVE)) { return; }
    if ($post->post_status !== 'publish') { return; }
    if (!is_post_type_viewable($post->post_type)) { return; }   // ordini, moduli...: non sono pagine del sito
    mcdx_static_queue(mcdx_static_urls_for($post));
    mcdx_static_dirty();
}, 20, 2);
add_action('transition_post_status', function ($new, $old, $post) {
    if (!is_object($post) || !is_post_type_viewable($post->post_type)) { return; }
    if ($old === 'publish' && $new !== 'publish') {             // tolto dal sito: pagina da cancellare, archivi da rifare
        $link = mcdx_static_old_link($post);
        mcdx_static_queue(array($link), 'static-remove');
        mcdx_static_queue(array_slice(mcdx_static_urls_for($post, $link), 1));
        mcdx_static_dirty();
    }
}, 10, 3);
add_action('wp_trash_post', function ($id) {                      // prima che lo slug cambi
    $post = get_post($id);
    if (!$post || $post->post_status !== 'publish' || !is_post_type_viewable($post->post_type)) { return; }
    $link = get_permalink($post);
    mcdx_static_queue(array($link), 'static-remove');
    mcdx_static_queue(array_slice(mcdx_static_urls_for($post, $link), 1));
    mcdx_static_dirty();
});
add_action('before_delete_post', function ($id) {
    $post = get_post($id);
    if (!$post || $post->post_status !== 'publish' || !is_post_type_viewable($post->post_type)) { return; }
    mcdx_static_queue(array(get_permalink($post)), 'static-remove');
    mcdx_static_queue(array_slice(mcdx_static_urls_for($post), 1));
    mcdx_static_dirty();
});
// termini: l'archivio del termine (nomi e descrizioni compaiono anche nei menu dei filtri: copia completa)
foreach (array('wp_update_nav_menu', 'customize_save_after', 'switch_theme', 'activated_plugin', 'deactivated_plugin',
               'created_term', 'edited_term', 'delete_term', 'upgrader_process_complete', 'update_option_blogname',
               'update_option_blogdescription', 'update_option_sidebars_widgets', 'update_option_permalink_structure',
               'update_option_page_on_front', 'update_option_show_on_front', 'update_option_page_for_posts',
               'update_option_posts_per_page', 'update_option_date_format', 'update_option_WPLANG') as $h) {
    add_action($h, 'mcdx_static_full');
}
add_action('updated_option', function ($opt) {
    if (strpos($opt, 'widget_') === 0 || strpos($opt, 'theme_mods_') === 0) { mcdx_static_full(); }
});

function mcdx_static_status() {
    $f = MCDX_STATIC_Q . '/static-status.json';
    $st = is_readable($f) ? json_decode((string) file_get_contents($f), true) : null;
    $dirty = (int) @file_get_contents(MCDX_STATIC_Q . '/static-dirty');
    $req = file_exists(MCDX_STATIC_Q . '/static-request');
    return array(is_array($st) ? $st : array(), $dirty, $req);
}

add_action('admin_bar_menu', function ($bar) {
    if (!current_user_can('edit_pages')) { return; }
    list($st, $dirty, $req) = mcdx_static_status();
    $ts = isset($st['ts']) ? (int) $st['ts'] : 0;
    if ($req || (isset($st['stato']) && $st['stato'] === 'in corso')) {
        $label = 'Pubblicazione in corso…';
    } elseif ($dirty > $ts) {
        $label = 'Modifiche da pubblicare';
    } elseif (isset($st['stato']) && $st['stato'] !== 'ok') {
        $label = 'Pubblicazione: ' . $st['stato'];
    } elseif ($ts) {
        $label = 'Pubblicato ' . date_i18n('d/m H:i', $ts + (int) (get_option('gmt_offset') * HOUR_IN_SECONDS));
    } else {
        $label = 'Sito non ancora pubblicato';
    }
    $bar->add_node(array('id' => 'mcdx-static', 'title' => esc_html($label)));
    $bar->add_node(array('id' => 'mcdx-static-now', 'parent' => 'mcdx-static', 'title' => 'Pubblica adesso',
        'href' => wp_nonce_url(admin_url('admin-post.php?action=mcdx_static_publish'), 'mcdx_static')));
    $bar->add_node(array('id' => 'mcdx-static-view', 'parent' => 'mcdx-static', 'title' => 'Apri il sito pubblico',
        'href' => (!empty($st['url']) ? $st['url'] : 'https://' . MCDX_STATIC_SITE) . '/', 'meta' => array('target' => '_blank')));
    if (!empty($st['messaggio']) && $st['stato'] !== 'ok') {
        $bar->add_node(array('id' => 'mcdx-static-msg', 'parent' => 'mcdx-static', 'title' => esc_html($st['messaggio'])));
    }
}, 95);

add_action('admin_post_mcdx_static_publish', function () {
    if (!current_user_can('edit_pages')) { wp_die('Permesso negato.'); }
    check_admin_referer('mcdx_static');
    @file_put_contents(MCDX_STATIC_Q . '/static-request', wp_get_current_user()->user_login);
    wp_safe_redirect(wp_get_referer() ? wp_get_referer() : admin_url());
    exit;
});
