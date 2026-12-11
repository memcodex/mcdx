<?php
/**
 * Plugin Name: Negozio ibrido (mcdx)
 * Description: Catalogo statico e carrello/cassa di WooCommerce sullo stesso dominio pubblico (mcdx sites shop). Indirizzi, email e notifiche di pagamento usano il dominio pubblico; il catalogo si ripubblica quando un prodotto va esaurito o torna disponibile.
 * Version: 1.0
 * Author: Memcodex – https://mcdx.dev
 * License: GPL-2.0-or-later
 * License URI: https://www.gnu.org/licenses/gpl-2.0.html
 */
if (!defined('ABSPATH')) { exit; }
define('MCDX_SHOP_PUBLIC', '__PUBLIC__');   // es. https://example.com
define('MCDX_SHOP_CMS', '__CMS__');         // es. cms.example.com
define('MCDX_SHOP_Q', '__QDIR__');
define('MCDX_SHOP_AJAX', '__AJAX__');       // azioni di admin-ajax consentite dal dominio pubblico (filtri del tema…)

function mcdx_shop_public_host() {
    return (string) parse_url(MCDX_SHOP_PUBLIC, PHP_URL_HOST);
}

/* La richiesta arriva dal dominio pubblico (il server web la passa qui solo per carrello, cassa, account e pagamenti). */
function mcdx_shop_is_public() {
    $h = strtolower(preg_replace('/:\d+$/', '', isset($_SERVER['HTTP_HOST']) ? (string) $_SERVER['HTTP_HOST'] : ''));
    $p = mcdx_shop_public_host();
    return $h !== '' && ($h === $p || $h === 'www.' . $p);
}

/* Indirizzo del CMS → indirizzo pubblico (l'amministrazione resta sul CMS). */
function mcdx_shop_pub($url) {
    if (!is_string($url) || $url === '') { return $url; }
    return preg_replace('#^https?://' . preg_quote(MCDX_SHOP_CMS, '#') . '(?![\w.-])(?!/wp-admin)#i', MCDX_SHOP_PUBLIC, $url);
}

function mcdx_shop_pub_text($text) {
    if (!is_string($text) || $text === '') { return $text; }
    return preg_replace('#https?://' . preg_quote(MCDX_SHOP_CMS, '#') . '(?![\w.-])(?!/wp-admin)#i', MCDX_SHOP_PUBLIC, $text);
}

/* admin-ajax dal dominio pubblico: solo le azioni consentite (mcdx sites shop … --ajax), il resto è 404. */
if (mcdx_shop_is_public() && defined('DOING_AJAX') && DOING_AJAX) {
    add_action('admin_init', function () {
        $ok = array_filter(explode(',', MCDX_SHOP_AJAX));
        $a = isset($_REQUEST['action']) ? (string) $_REQUEST['action'] : '';
        if (!in_array($a, $ok, true)) { status_header(404); exit; }
    }, 0);
}

if (mcdx_shop_is_public()) {
    // indirizzo del sito = dominio pubblico: link, reindirizzamenti, cookie e pagamenti restano sul dominio del negozio
    add_filter('option_home', function () { return MCDX_SHOP_PUBLIC; }, 99);
    add_filter('option_siteurl', function () { return MCDX_SHOP_PUBLIC; }, 99);
    // le costanti dei percorsi sono già calcolate dal CMS: si correggono gli indirizzi dei file
    foreach (array('content_url', 'plugins_url', 'theme_root_uri', 'stylesheet_directory_uri', 'template_directory_uri',
                   'script_loader_src', 'style_loader_src', 'wp_get_attachment_url', 'wp_redirect') as $f) {
        add_filter($f, 'mcdx_shop_pub', 99);
    }
    add_filter('upload_dir', function ($u) {
        $u['url'] = mcdx_shop_pub($u['url']);
        $u['baseurl'] = mcdx_shop_pub($u['baseurl']);
        return $u;
    }, 99);
    add_filter('wp_calculate_image_srcset', function ($s) {
        foreach ((array) $s as $k => $v) { if (isset($v['url'])) { $s[$k]['url'] = mcdx_shop_pub($v['url']); } }
        return $s;
    }, 99);
    // indirizzi scritti a mano nelle opzioni di temi e plugin (logo di Redux, Elementor…) non passano dai filtri:
    // si correggono nella pagina finita, come nella copia statica
    add_action('template_redirect', function () { ob_start('mcdx_shop_pub_text'); }, 0);
    // le pagine dinamiche non vanno nei motori di ricerca né nelle cache intermedie
    add_action('send_headers', function () {
        header('X-Robots-Tag: noindex, nofollow', true);
        header('Cache-Control: no-store, private', true);
    });
}

/* Store API (blocchi carrello/mini-carrello): il nonce scritto nelle pagine statiche può essere scaduto o di un
   altro visitatore. Sul dominio pubblico vale al suo posto il controllo dell'origine, che il browser imposta da sé:
   una richiesta che parte da un altro sito non passa. */
add_filter('woocommerce_store_api_disable_nonce_check', function ($off) {
    if ($off || !mcdx_shop_is_public()) { return $off; }
    $fetch = isset($_SERVER['HTTP_SEC_FETCH_SITE']) ? (string) $_SERVER['HTTP_SEC_FETCH_SITE'] : '';
    if ($fetch !== '') { return $fetch === 'same-origin'; }
    $origin = strtolower(rtrim(isset($_SERVER['HTTP_ORIGIN']) ? (string) $_SERVER['HTTP_ORIGIN'] : '', '/'));
    $p = mcdx_shop_public_host();
    return $origin !== '' && in_array(preg_replace('#^https?://#', '', $origin), array($p, 'www.' . $p), true);
});

/* Notifiche dei sistemi di pagamento (wc-api): sempre sul dominio pubblico, anche se registrate dall'amministrazione. */
add_filter('woocommerce_api_request_url', 'mcdx_shop_pub', 99);

/* Email ai clienti (anche da amministrazione e cron): link al negozio pubblico; quelli a /wp-admin restano sul CMS. */
add_filter('wp_mail', function ($a) {
    if (isset($a['message'])) { $a['message'] = mcdx_shop_pub_text($a['message']); }
    return $a;
}, 99);

/* Reindirizzamenti dal CMS al negozio pubblico (es. dopo il pagamento) consentiti. */
add_filter('allowed_redirect_hosts', function ($hosts) {
    $hosts[] = mcdx_shop_public_host();
    return $hosts;
});

/* Catalogo statico aggiornato quando un prodotto va esaurito o torna disponibile (anche per un ordine):
   solo la scheda del prodotto e gli archivi in cui compare (pubblicazione incrementale). */
function mcdx_shop_dirty($id = 0) {
    $id = (int) $id;
    if ($id && ($p = get_post($id)) && $p->post_type === 'product_variation') { $id = (int) $p->post_parent; }
    if ($id && function_exists('mcdx_static_urls_for') && function_exists('mcdx_static_queue')) {
        mcdx_static_queue(mcdx_static_urls_for($id));
    } else {
        @file_put_contents(MCDX_SHOP_Q . '/static-full', (string) time());
    }
    @file_put_contents(MCDX_SHOP_Q . '/static-dirty', (string) time());
}
add_action('woocommerce_product_set_stock_status', 'mcdx_shop_dirty');
add_action('woocommerce_variation_set_stock_status', 'mcdx_shop_dirty');
