<?php
/**
 * Plugin Name: MCDX Authelia
 * Description: Un solo login: chi è entrato con Authelia entra anche in WordPress, con l'utente che ha la stessa email. Gestito da mcdx.
 * Version: 1.0
 * License: MIT
 *
 * L'email arriva da nginx (fastcgi_param MCDX_AUTH_EMAIL, impostato dalla risposta di Authelia): non è un'intestazione
 * HTTP, quindi chi visita non può inviarla né falsificarla. Nessun utente viene creato: senza un account WordPress
 * con quella email resta il login normale di WordPress.
 */
if (!defined('ABSPATH')) exit;

function mcdx_authelia_email() {
    $e = isset($_SERVER['MCDX_AUTH_EMAIL']) ? strtolower(trim((string) $_SERVER['MCDX_AUTH_EMAIL'])) : '';
    return is_email($e) ? $e : '';
}

add_action('init', function () {
    if (wp_doing_cron() || (defined('WP_CLI') && WP_CLI)) return;
    $email = mcdx_authelia_email();
    if (!$email) return;
    $u = get_user_by('email', $email);
    if (!$u) return;
    if (is_user_logged_in()) {
        if (get_current_user_id() === $u->ID) return;
        wp_logout();   // in WordPress con un altro utente: vale chi è entrato in Authelia
    }
    wp_set_current_user($u->ID);
    wp_set_auth_cookie($u->ID, false, is_ssl());
    do_action('wp_login', $u->user_login, $u);
}, 1);

// la pagina di login non serve più: si va dritti alla bacheca (o dove si stava andando)
add_action('login_init', function () {
    $azione = $_REQUEST['action'] ?? 'login';
    if ($azione !== 'login' || !is_user_logged_in() || !mcdx_authelia_email()) return;
    wp_safe_redirect(!empty($_REQUEST['redirect_to']) ? wp_unslash($_REQUEST['redirect_to']) : admin_url());
    exit;
});

// uscire da WordPress fa uscire anche da Authelia (altrimenti si rientrerebbe subito)
add_filter('logout_redirect', function ($dove) {
    return mcdx_authelia_email() ? home_url('/authelia/logout?rd=' . rawurlencode(home_url('/'))) : $dove;
}, 99);

